"""Rig, skin, animate and export a finished Forge2 dragon (Body + Studs) for Roblox.

Landmarks come from the mesh itself (feet, legs, chest, head, tail, wings), the bone names match the
BlockForge rig so its clips carry over, and the skin is region-aware: wing vertices only follow wing
bones, legs only leg bones, the trunk only the trunk/neck/tail chain; blending only near joints,
max 2 bones per vertex, and every stud follows the single bone under it (rigid).
usage: rig2.py IN.glb OUT_DIR NAME"""
import bpy, sys, os, math, numpy as np
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'blockforge', 'kit'))
import rigkit as rk
import blockkit as bk

src, OUT, NAME = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
HT = 6.0
AX, AY, AZ = (1, 0, 0), (0, 1, 0), (0, 0, 1)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
body = bpy.data.objects.get('Body') or [o for o in bpy.data.objects if o.type == 'MESH' and 'Stud' not in o.name][0]
studs = bpy.data.objects.get('Studs')
meshes = [o for o in (body, studs) if o]
for o in meshes:
    o.parent = None
    bpy.context.view_layer.objects.active = o
for o in list(bpy.data.objects):
    if o.type != 'MESH':
        bpy.data.objects.remove(o)
P = np.array([o.matrix_world @ v.co for o in meshes for v in o.data.vertices])
lo, hi = P.min(0), P.max(0)
S = HT / (hi[2] - lo[2])
T = Matrix.Scale(S, 4) @ Matrix.Translation(V((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
for o in meshes:
    o.data.transform(T @ o.matrix_world)
    o.matrix_world = Matrix.Identity(4)
BV = np.array([v.co for v in body.data.vertices])

# ---------------- landmarks (left side = +X, front = -Y)
L = BV[BV[:, 0] > 0]
feet = L[L[:, 2] < 0.05 * HT]
ys = np.sort(feet[:, 1])
gap = np.argmax(np.diff(ys))
split = (ys[gap] + ys[gap + 1]) / 2
ff, hf = feet[feet[:, 1] < split], feet[feet[:, 1] >= split]
fc, hc = ff.mean(0), hf.mean(0)
fc[2] = hc[2] = 0.0
toe_f, toe_h = ff[:, 1].min(), hf[:, 1].min()

core = BV[np.abs(BV[:, 0]) < 0.12 * HT]
head_pts = core[core[:, 2] > 0.5 * HT]
snout_y = head_pts[:, 1].min()
near = head_pts[head_pts[:, 1] < snout_y + 0.07 * HT]
head_z = float(np.median(near[:, 2]))
tail_pts = core[core[:, 1] > hc[1] + 0.05 * HT]
tail_tip = tail_pts[np.argmax(tail_pts[:, 1])]

wing = L[(L[:, 0] > 0.22 * HT) & (L[:, 2] > 0.5 * HT)]
w_tip = wing[np.argmax(wing[:, 0] * 1.0 + wing[:, 2] * 0.4)]
# leading edge: highest point in x-bins
xb = np.linspace(0.22 * HT, w_tip[0], 6)
lead = []
for a, b in zip(xb[:-1], xb[1:]):
    s = wing[(wing[:, 0] >= a) & (wing[:, 0] < b)]
    if len(s):
        lead.append(s[np.argmax(s[:, 2])])
lead = np.array(lead)

sh_z, hip_z = 0.46 * HT, 0.42 * HT
chest = V((0, fc[1] + 0.02 * HT, sh_z))
hips = V((0, hc[1], hip_z))
spine = (chest + hips) / 2
neck_base = V((0, fc[1] - 0.04 * HT, 0.58 * HT))
head_c = V((0, snout_y + 0.17 * HT, head_z + 0.02 * HT))
neck_mid = (neck_base + head_c) / 2 + V((0, 0.02 * HT, 0.03 * HT))
snout = V((0, snout_y, head_z))
jaw0 = V((0, snout_y + 0.13 * HT, head_z - 0.06 * HT))
jaw1 = V((0, snout_y + 0.01 * HT, head_z - 0.07 * HT))
tail = [hips + V((0, 0.08 * HT, -0.02 * HT))]
tt = V(tail_tip.tolist())
for i in range(1, 6):
    t = i / 5
    p = tail[0].lerp(tt, t)
    p.z = tail[0].z + (tt.z - tail[0].z) * (t ** 0.8)
    tail.append(p)

bones = [('HumanoidRootPart', (0, 0, 0), (0, 0, 1.5), None, None),
         ('Hips', hips, hips + V((0, 0.06 * HT, 0)), 'HumanoidRootPart', AZ),
         ('Spine', hips + V((0, -0.005 * HT, 0)), spine, 'Hips', AZ),
         ('Chest', spine, chest, 'Spine', AZ),
         ('Neck1', chest, neck_base, 'Chest', AY),
         ('Neck2', neck_base, neck_mid, 'Neck1', AY),
         ('Head', neck_mid, snout, 'Neck2', AZ),
         ('Jaw', jaw0, jaw1, 'Head', AZ)]
for i in range(5):
    bones.append((f'Tail{i + 1}', tail[i], tail[i + 1], 'Hips' if i == 0 else f'Tail{i}', AZ))
wr = V((0.13 * HT, fc[1] + 0.09 * HT, 0.62 * HT))
lp = [V(p.tolist()) for p in lead]
w_el = lp[len(lp) // 3] if len(lp) > 2 else wr.lerp(V(w_tip.tolist()), 0.35)
w_wr = lp[(2 * len(lp)) // 3] if len(lp) > 2 else wr.lerp(V(w_tip.tolist()), 0.7)
w_tp = V(w_tip.tolist())
for sl, sx in (('L', 1), ('R', -1)):
    m = lambda v: V((v.x * sx, v.y, v.z))
    fx = fc[0] * 0.85
    hx = hc[0] * 0.85
    bones += [(f'UpperArm.{sl}', m(V((fx, fc[1], sh_z - 0.03 * HT))), m(V((fc[0], fc[1] - 0.02 * HT, 0.24 * HT))), 'Chest', (0, -1, 0)),
              (f'LowerArm.{sl}', m(V((fc[0], fc[1] - 0.02 * HT, 0.24 * HT))), m(V((fc[0], fc[1], 0.07 * HT))), f'UpperArm.{sl}', (0, -1, 0)),
              (f'Hand.{sl}', m(V((fc[0], fc[1], 0.07 * HT))), m(V((fc[0], toe_f, 0.02 * HT))), f'LowerArm.{sl}', AZ),
              (f'Thigh.{sl}', m(V((hx, hc[1], hip_z - 0.02 * HT))), m(V((hc[0], hc[1] + 0.03 * HT, 0.23 * HT))), 'Hips', (0, -1, 0)),
              (f'Shin.{sl}', m(V((hc[0], hc[1] + 0.03 * HT, 0.23 * HT))), m(V((hc[0], hc[1], 0.07 * HT))), f'Thigh.{sl}', (0, -1, 0)),
              (f'Foot.{sl}', m(V((hc[0], hc[1], 0.07 * HT))), m(V((hc[0], toe_h, 0.02 * HT))), f'Shin.{sl}', AZ),
              (f'Wing1.{sl}', m(wr), m(w_el), 'Chest', (0, -1, 0)),
              (f'Wing2.{sl}', m(w_el), m(w_wr), f'Wing1.{sl}', (0, -1, 0)),
              (f'WingHand.{sl}', m(w_wr), m(w_tp), f'Wing2.{sl}', (0, -1, 0))]
arm = rk.make_armature(NAME, bones)
B = {b[0]: (np.array(b[1][:]), np.array(b[2][:])) for b in bones}

# ---------------- skin
TRUNK = ['Hips', 'Spine', 'Chest', 'Neck1', 'Neck2', 'Head', 'Tail1', 'Tail2', 'Tail3', 'Tail4', 'Tail5']


def seg_dist(p, a, b):
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


def region(p):
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    side = np.where(p[:, 0] >= 0, 'L', 'R')
    out = np.full(len(p), 'trunk', object)
    wingm = (((x > 0.16 * HT) & (z > 0.47 * HT)) | ((x > 0.40 * HT) & (z > 0.30 * HT))) & (y > snout_y + 0.2 * HT)
    out[wingm] = 'wing'
    legf = (z < 0.36 * HT) & (np.hypot(x - abs(fc[0]), y - fc[1]) < 0.16 * HT) & ~wingm
    legh = (z < 0.33 * HT) & (np.hypot(x - abs(hc[0]), y - hc[1]) < 0.16 * HT) & ~wingm & ~legf
    out[legf] = 'front'
    out[legh] = 'hind'
    return out, side


def weights(p):
    reg, side = region(p)
    W = []
    for i in range(len(p)):
        r, sl = reg[i], side[i]
        if r == 'wing':
            names = [f'Wing1.{sl}', f'Wing2.{sl}', f'WingHand.{sl}']
        elif r == 'front':
            names = [f'UpperArm.{sl}', f'LowerArm.{sl}', f'Hand.{sl}']
        elif r == 'hind':
            names = [f'Thigh.{sl}', f'Shin.{sl}', f'Foot.{sl}']
        else:
            names = TRUNK
        W.append(names)
    return reg, W


def assign(ob, rigid_groups=None):
    me = ob.data
    pts = np.array([v.co for v in me.vertices])
    reg, cand = weights(pts)
    groups = {}
    jaw_m = (np.abs(pts[:, 0]) < 0.1 * HT) & (pts[:, 1] < B['Jaw'][0][1] + 0.01 * HT) & \
            (pts[:, 2] < B['Jaw'][0][2] + 0.005 * HT) & (pts[:, 2] > B['Jaw'][1][2] - 0.06 * HT)
    res = []
    for i, p in enumerate(pts):
        if jaw_m[i]:
            res.append([('Jaw', 1.0)])
            continue
        names = cand[i]
        d = np.array([seg_dist(p[None], *B[n])[0] for n in names])
        o = np.argsort(d)[:2]
        w = 1.0 / (d[o] + 0.02 * HT) ** 4
        w /= w.sum()
        if w[1] < 0.08:
            res.append([(names[o[0]], 1.0)])
        else:
            res.append([(names[o[0]], float(w[0])), (names[o[1]], float(w[1]))])
    if rigid_groups is not None:          # each stud: one bone (the dominant one of its 8 verts)
        for g in rigid_groups:
            tally = {}
            for vi in g:
                for n, w in res[vi]:
                    tally[n] = tally.get(n, 0) + w
            top = max(tally, key=tally.get)
            for vi in g:
                res[vi] = [(top, 1.0)]
    for vi, lst in enumerate(res):
        for n, w in lst:
            if n not in groups:
                groups[n] = ob.vertex_groups.new(name=n)
            groups[n].add([vi], w, 'REPLACE')
    mod = ob.modifiers.new('Armature', 'ARMATURE'); mod.object = arm
    ob.parent = arm
    return reg


assign(body)
if studs:
    # one group per stud: vertices are split per face on import, so group by position clusters
    sv = np.array([v.co for v in studs.data.vertices])
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    pairs = cKDTree(sv).query_pairs(1e-5, output_type='ndarray')
    rows = [pairs[:, 0]] if len(pairs) else []
    e = []
    for poly in studs.data.polygons:
        vs = list(poly.vertices)
        e += [(vs[i], vs[(i + 1) % len(vs)]) for i in range(len(vs))]
    e = np.array(e)
    if len(pairs): e = np.concatenate([e, pairs])
    g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(sv), len(sv)))
    nc, lab = connected_components(g, directed=False)
    assign(studs, [np.where(lab == c)[0].tolist() for c in range(nc)])
    print('stud groups', nc)


# ---------------- clips (same as the BlockForge rig)
def sine_keys(n, frames, amp, phase=0.0, cycles=1, base=0.0):
    return [(1 + round(i * frames / n), base + amp * math.sin(2 * math.pi * (cycles * i / n) + phase)) for i in range(n + 1)]


def clips(arm):
    def flap(keys, sl, s): return [(f, [(AY, -v * s)], None) for f, v in keys]
    side = {'L': 1, 'R': -1}
    n, F = 8, 60
    k = {'Chest': [(f, [(AX, v)], None) for f, v in sine_keys(n, F, 1.5)],
         'Neck2': [(f, [(AX, v)], None) for f, v in sine_keys(n, F, 2.5, 0.6)],
         'Head': [(f, [(AX, v), (AZ, v * 0.8)], None) for f, v in sine_keys(n, F, 3.0, 1.2)],
         'Jaw': [(f, [(AX, 4 + v)], None) for f, v in sine_keys(n, F, 3.0, 1.0)]}
    for i in range(1, 6): k[f'Tail{i}'] = [(f, [(AZ, v)], None) for f, v in sine_keys(n, F, 4.0, -0.5 * i)]
    for sl in 'LR': k[f'Wing1.{sl}'] = flap(sine_keys(n, F, 5.0), sl, side[sl])
    rk.add_clip(arm, 'Idle', F + 1, k)
    n, F = 12, 36
    k = {'Hips': [(f, [], (0, 0, 0.06 * v)) for f, v in sine_keys(n, F, 1.0, 0, 2)],
         'Chest': [(f, [(AZ, v)], None) for f, v in sine_keys(n, F, 3.0)],
         'Head': [(f, [(AX, v)], None) for f, v in sine_keys(n, F, 3.0, 0.5, 2)]}
    for i in range(1, 6): k[f'Tail{i}'] = [(f, [(AZ, v)], None) for f, v in sine_keys(n, F, 6.0, -0.6 * i)]
    for leg, ph in (('UpperArm.L', 0), ('Thigh.R', 0), ('UpperArm.R', math.pi), ('Thigh.L', math.pi)):
        k[leg] = [(f, [(AX, v)], None) for f, v in sine_keys(n, F, 18.0, ph)]
        low = leg.replace('UpperArm', 'LowerArm').replace('Thigh', 'Shin')
        k[low] = [(f, [(AX, -max(0.0, v))], None) for f, v in sine_keys(n, F, 20.0, ph + math.pi / 2)]
    for sl in 'LR': k[f'Wing1.{sl}'] = flap(sine_keys(n, F, 4.0, 0, 2), sl, side[sl])
    rk.add_clip(arm, 'Walk', F + 1, k)
    F = 75
    def env(a): return [(1, 0), (14, a * 0.6), (26, a), (52, a), (66, a * 0.3), (F + 1, 0)]
    k = {'Neck2': [(f, [(AX, -v)], None) for f, v in env(10)],
         'Head': [(f, [(AX, -v)], None) for f, v in env(22)],
         'Jaw': [(f, [(AX, v)], None) for f, v in env(28)],
         'Chest': [(f, [(AX, -v)], None) for f, v in env(5)]}
    for sl in 'LR':
        k[f'Wing1.{sl}'] = [(f, [(AY, -v * side[sl])], None) for f, v in
                            [(1, 0), (14, 18), (24, -10), (34, 18), (44, -10), (54, 14), (66, 4), (F + 1, 0)]]
    rk.add_clip(arm, 'Roar', F + 1, k)
    n, F = 12, 30
    k = {'Hips': [(f, [], (0, 0, 0.2 * v)) for f, v in sine_keys(n, F, 1.0, math.pi)]}
    for sl in 'LR':
        k[f'Wing1.{sl}'] = flap(sine_keys(n, F, 26.0, 0, 1, 12.0), sl, side[sl])
        k[f'WingHand.{sl}'] = flap(sine_keys(n, F, 12.0, -0.8), sl, side[sl])
        k[f'UpperArm.{sl}'] = [(1, [(AX, 40)], None), (F + 1, [(AX, 40)], None)]
        k[f'Thigh.{sl}'] = [(1, [(AX, 45)], None), (F + 1, [(AX, 45)], None)]
    for i in range(1, 6): k[f'Tail{i}'] = [(f, [(AX, -3), (AZ, v)], None) for f, v in sine_keys(n, F, 3.0, -0.5 * i)]
    rk.add_clip(arm, 'Fly', F + 1, k)


clips(arm)
bpy.context.scene.render.fps = 30

# ---------------- checks
for o in meshes:
    nb = [sum(1 for g in v.groups if g.weight > 0) for v in o.data.vertices]
    print(o.name, 'tris', sum(len(p.vertices) - 2 for p in o.data.polygons), 'max bones/vertex', max(nb),
          'unweighted', sum(1 for x in nb if x == 0))

# ---------------- export
for o in bpy.context.scene.objects: o.select_set(False)
arm.select_set(True)
for o in meshes: o.select_set(True)
bpy.context.view_layer.objects.active = arm
glb = os.path.join(OUT, NAME + '.glb'); fbx = os.path.join(OUT, NAME + '.fbx')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_animations=True,
                          export_animation_mode='ACTIONS', export_apply=False, export_yup=True)
bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
                         bake_anim_force_startend_keying=True, path_mode='COPY', embed_textures=True,
                         axis_forward='-Z', axis_up='Y', apply_scale_options='FBX_SCALE_ALL')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, NAME + '.blend'))
print('EXPORTED', glb, fbx)

# ---------------- clip sheet (Workbench, fast)
if '--sheet' in sys.argv:
    from PIL import Image
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'STUDIO'
    sc.display.shading.color_type = 'TEXTURE'
    sc.render.resolution_x, sc.render.resolution_y = 420, 300
    sc.view_settings.view_transform = 'Standard'
    bk.camera((11, -13, 6.5), (0, 0.3, 2.6), lens=40)
    ad = arm.animation_data
    rows = []
    for tr in ad.nla_tracks:
        act = tr.strips[0].action; F = int(act.frame_range[1]); ad.action = act
        tiles = []
        for f in [1 + round(i * (F - 1) / 4) for i in range(5)]:
            sc.frame_set(f); sc.render.filepath = '/tmp/_clip.png'; bpy.ops.render.render(write_still=True)
            tiles.append(Image.open('/tmp/_clip.png').convert('RGB'))
        rows.append(tiles)
    ad.action = None
    sh = Image.new('RGB', (420 * 5, 300 * len(rows)), 'white')
    for r, tiles in enumerate(rows):
        for c, t in enumerate(tiles): sh.paste(t, (c * 420, r * 300))
    sh.save(os.path.join(OUT, NAME + '_clips.png')); print('SHEET', os.path.join(OUT, NAME + '_clips.png'))
