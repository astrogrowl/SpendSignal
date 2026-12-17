"""Build the shared 3D guide for Forge3 from an AI multi-view mesh.

Frame: height HT=10 (ground z=0 to top of wings/horns), centred on x/y bounds, creature faces -Y,
+X is the creature's LEFT, mirror-symmetric about x=0.
Writes guide/guide.glb, guide/guide.npz (V,F), guide/cams.json (fitted to the concept views),
guide/landmarks.json and guide/guide_sheet.png.
usage (bvenv python): guide_build.py AI_MESH.glb [OUT_DIR=guide]"""
import bpy, bmesh, sys, os, json, math, numpy as np
from mathutils import Matrix, Vector
from scipy import ndimage
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = os.path.join(HERE, '..', 'forge2', 'fire', 'views')
src = sys.argv[1]
OUT = os.path.join(HERE, sys.argv[2] if len(sys.argv) > 2 else 'guide')
os.makedirs(OUT, exist_ok=True)
HT = 10.0

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
o = [x for x in bpy.data.objects if x.type == 'MESH'][0]
bpy.context.view_layer.objects.active = o
o.select_set(True)
bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
me = o.data
V = np.array([v.co for v in me.vertices])
lo, hi = V.min(0), V.max(0)
me.transform(Matrix.Scale(HT / (hi[2] - lo[2]), 4) @
             Matrix.Translation(Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))))
bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bmesh.ops.symmetrize(bm, input=bm.verts[:] + bm.edges[:] + bm.faces[:], direction='X', dist=1e-4)
bm.to_mesh(me); bm.free()
n0 = len(me.polygons)
m = o.modifiers.new('d', 'DECIMATE'); m.ratio = 160000 / max(n0, 1); m.use_symmetry = True; m.symmetry_axis = 'X'
bpy.ops.object.modifier_apply(modifier='d')
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.quads_convert_to_tris()
bpy.ops.object.mode_set(mode='OBJECT')
o.name = 'Guide'
V = np.array([v.co for v in me.vertices], np.float64)
F = np.array([list(p.vertices) for p in me.polygons], np.int64)
np.savez(os.path.join(OUT, 'guide.npz'), V=V, F=F)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'guide.glb'), export_format='GLB')
print('guide tris', len(F), 'bounds', V.min(0).round(2), V.max(0).round(2), flush=True)


# ---------------- camera fit (orthographic, per concept view)
def basis(dv):
    dv = np.asarray(dv, float); dv /= np.linalg.norm(dv)
    f = -dv; r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); u = np.cross(r, f)
    return f, r, u


def proj(cam, P):
    f, r, u = basis(cam['d'])
    return np.stack([P @ r * cam['s'] + cam['tx'], -(P @ u) * cam['s'] + cam['ty']], -1), P @ f


def concept_mask(name):
    im = cv2.cvtColor(cv2.imread(os.path.join(VIEWS, name + '.png')), cv2.COLOR_BGR2RGB)
    msk = (255 - im.astype(int)).max(-1) > 28
    msk = ndimage.binary_fill_holes(ndimage.binary_opening(msk, iterations=1))
    lab, n = ndimage.label(msk); sz = ndimage.sum(msk, lab, range(1, n + 1))
    return np.isin(lab, 1 + np.where(sz > 0.002 * msk.size)[0])


rng = np.random.default_rng(0)
A = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
ft = rng.choice(len(F), 500000, p=A / A.sum())
rr = rng.random((500000, 2)); rr[rr.sum(1) > 1] = 1 - rr[rr.sum(1) > 1]
SP = V[F[ft, 0]] + rr[:, :1] * (V[F[ft, 1]] - V[F[ft, 0]]) + rr[:, 1:] * (V[F[ft, 2]] - V[F[ft, 0]])


def iou(cam, ms, k):
    P2, _ = proj(cam, SP); P2 = P2 / k
    H, W = ms.shape
    x = P2[:, 0].astype(int); y = P2[:, 1].astype(int)
    ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
    mm = np.zeros((H, W), bool); mm[y[ok], x[ok]] = True
    mm = ndimage.binary_closing(mm, iterations=1)
    return (mm & ms).sum() / max(1, (mm | ms).sum())


def fit(dv, mask):
    k = 4
    ms = cv2.resize(mask.astype(np.uint8), (mask.shape[1] // k, mask.shape[0] // k), interpolation=cv2.INTER_AREA) > 0
    f, r, u = basis(dv); x, y = SP @ r, SP @ u
    ys, xs = np.where(mask)
    s = (ys.max() - ys.min()) / (y.max() - y.min())
    cam = dict(d=list(map(float, dv)), s=float(s), tx=float((xs.min() + xs.max()) / 2 - s * (x.min() + x.max()) / 2),
               ty=float(ys.max() + s * y.min()))
    best = iou(cam, ms, k); steps = {'s': cam['s'] * 0.08, 'tx': 24.0, 'ty': 24.0}
    for _ in range(7):
        imp = True
        while imp:
            imp = False
            for key in ('s', 'tx', 'ty'):
                for sg in (1, -1):
                    c2 = dict(cam); c2[key] += sg * steps[key]; sc = iou(c2, ms, k)
                    if sc > best + 1e-4: cam, best, imp = c2, sc, True
        steps = {kk: v * 0.5 for kk, v in steps.items()}
    return cam, best


def dirv(az, el):
    a, e = np.radians(az), np.radians(el)
    return np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])


cams = {}
for name, (az, el) in {'front': (0, 0), 'side': (90, 0), 'back': (180, 0)}.items():
    cams[name], sc = fit(dirv(az, el), concept_mask(name)); cams[name]['iou'] = round(float(sc), 3)
    print(name, cams[name]['iou'], flush=True)
best = None
mq = concept_mask('threequarter')
for az in (25, 35, 45):
    for el in (5, 15, 25):
        c, sc = fit(dirv(az, el), mq)
        if best is None or sc > best[1]: best = (c, sc)
best[0]['iou'] = round(float(best[1]), 3); cams['threequarter'] = best[0]
print('threequarter', cams['threequarter']['iou'], np.round(cams['threequarter']['d'], 3), flush=True)
for c in cams.values():
    c['W'] = 1024; c['H'] = 1024
json.dump(cams, open(os.path.join(OUT, 'cams.json'), 'w'), indent=1)

# ---------------- landmarks and joints (+X side measured, mirrored for R)
L = V[V[:, 0] > 0]
feet = L[L[:, 2] < 0.05 * HT]
ys = np.sort(feet[:, 1]); gap = np.argmax(np.diff(ys)); split = (ys[gap] + ys[gap + 1]) / 2
ff, hf = feet[feet[:, 1] < split], feet[feet[:, 1] >= split]
fc, hc = ff.mean(0), hf.mean(0)
core = V[np.abs(V[:, 0]) < 0.12 * HT]
head = core[core[:, 2] > 0.5 * HT]
snout_y = float(head[:, 1].min())
head_z = float(np.median(head[head[:, 1] < snout_y + 0.07 * HT][:, 2]))
tail = core[core[:, 1] > hc[1] + 0.05 * HT]
tip = tail[np.argmax(tail[:, 1])]
wing = L[(L[:, 0] > 0.22 * HT) & (L[:, 2] > 0.5 * HT)]
wtip = wing[np.argmax(wing[:, 0] + 0.4 * wing[:, 2])]
r3 = lambda a: [round(float(x), 3) for x in a]
lm = dict(
    frame='height 10, ground z=0, faces -Y, +X = creature LEFT, symmetric about x=0; R side = mirror (x -> -x)',
    bounds=dict(min=r3(V.min(0)), max=r3(V.max(0))),
    front_foot_L=r3([fc[0], fc[1], 0]), front_foot_L_toe_y=round(float(ff[:, 1].min()), 3),
    hind_foot_L=r3([hc[0], hc[1], 0]), hind_foot_L_toe_y=round(float(hf[:, 1].min()), 3),
    snout_tip=r3([0, snout_y, head_z]), head_top_z=round(float(head[:, 2].max()), 3),
    tail_tip=r3([0, tip[1], tip[2]]),
    wing_tip_L=r3(wtip),
    joints=dict(
        shoulder_L=r3([fc[0] * 0.85, fc[1], 0.43 * HT]), elbow_L=r3([fc[0], fc[1] - 0.02 * HT, 0.24 * HT]),
        wrist_L=r3([fc[0], fc[1], 0.07 * HT]),
        hip_L=r3([hc[0] * 0.85, hc[1], 0.40 * HT]), knee_L=r3([hc[0], hc[1] + 0.03 * HT, 0.23 * HT]),
        ankle_L=r3([hc[0], hc[1], 0.07 * HT]),
        chest=r3([0, fc[1] + 0.02 * HT, 0.46 * HT]), hips=r3([0, hc[1], 0.42 * HT]),
        neck_base=r3([0, fc[1] - 0.04 * HT, 0.58 * HT]), head_pivot=r3([0, snout_y + 0.17 * HT, head_z + 0.02 * HT]),
        wing_root_L=r3([0.13 * HT, fc[1] + 0.09 * HT, 0.62 * HT]),
    ),
)
json.dump(lm, open(os.path.join(OUT, 'landmarks.json'), 'w'), indent=1)
print(json.dumps(lm, indent=1))
