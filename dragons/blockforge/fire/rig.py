"""Rig, animate, pose and export the fire dragon.

Run: /root/bvenv/bin/python rig.py [preview]
Writes out/FireDragon.blend (editable design file: model, rig, clips, render stage),
out/FireDragon.glb and out/FireDragon.fbx (game meshes: Body, Wings, Glow, one palette texture),
out/hero.png (posed hero render) and out/clips.png (frames from every clip).
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kit'))
import bpy
from mathutils import Vector as V
import build as B
import blockkit as bk
import rigkit as rk

OUT = B.OUT
NAME = 'FireDragon'
FPS = 30
AX, AY, AZ = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def bone_table():
    P = B.JOINTS['chain']; J = B.JOINTS
    t = [('HumanoidRootPart', (0, 0, 0), (0, 0, 1.5), None, None),
         ('Hips', P[8], P[8] + V((0, -0.9, 0.05)), 'HumanoidRootPart', AZ),
         ('Spine', P[8] + V((0, -0.02, 0)), P[6], 'Hips', AZ),
         ('Chest', P[6], P[4], 'Spine', AZ),
         ('Neck1', P[4], P[2], 'Chest', AY),
         ('Neck2', P[2], P[0], 'Neck1', AY),
         ('Head', J['head'][0], J['head'][1], 'Neck2', AZ),
         ('Jaw', J['jaw'][0], J['jaw'][1], 'Head', AZ),
         ('Tail1', P[9], P[10], 'Hips', AZ), ('Tail2', P[10], P[11], 'Tail1', AZ),
         ('Tail3', P[11], P[12], 'Tail2', AZ), ('Tail4', P[12], P[13], 'Tail3', AZ),
         ('Tail5', P[13], J['tail_tip'], 'Tail4', AZ)]
    for sl in 'LR':
        f, h, w = J[f'front.{sl}'], J[f'hind.{sl}'], J[f'wing.{sl}']
        t += [(f'UpperArm.{sl}', f[0], f[1], 'Chest', (0, -1, 0)), (f'LowerArm.{sl}', f[1], f[2], f'UpperArm.{sl}', (0, -1, 0)),
              (f'Hand.{sl}', f[2], f[3], f'LowerArm.{sl}', AZ),
              (f'Thigh.{sl}', h[0], h[1], 'Hips', (0, -1, 0)), (f'Shin.{sl}', h[1], h[2], f'Thigh.{sl}', (0, -1, 0)),
              (f'Foot.{sl}', h[2], h[3], f'Shin.{sl}', AZ),
              (f'Wing1.{sl}', w[0], w[1], 'Chest', (0, -1, 0)), (f'Wing2.{sl}', w[1], w[2], f'Wing1.{sl}', (0, -1, 0)),
              (f'WingHand.{sl}', w[2], w[3], f'Wing2.{sl}', (0, -1, 0))]
    return t


def sine_keys(n, frames, amp, phase=0.0, cycles=1, base=0.0):
    """n+1 evenly spaced keys of a whole-number sine loop: [(frame, value)]."""
    return [(1 + round(i*frames/n), base + amp*math.sin(2*math.pi*(cycles*i/n) + phase)) for i in range(n + 1)]


def clips(arm):
    # wing flap: rotation about the body axis (+Y lifts the right wing, -Y lifts the left)
    def flap(keys, sl, axis_sign): return [(f, [(AY, -v*axis_sign)], None) for f, v in keys]
    side = {'L': 1, 'R': -1}

    # Idle: 2 s loop -- breathing, head sway, slow wing breathing, tail sway
    n, F = 8, 60
    k = {'Chest': [(f, [(AX, v)], None) for f, v in sine_keys(n, F, 1.5)],
         'Neck2': [(f, [(AX, v)], None) for f, v in sine_keys(n, F, 2.5, 0.6)],
         'Head': [(f, [(AX, v), (AZ, v*0.8)], None) for f, v in sine_keys(n, F, 3.0, 1.2)],
         'Jaw': [(f, [(AX, 6 + v)], None) for f, v in sine_keys(n, F, 4.0, 1.0)]}
    for i in range(1, 6): k[f'Tail{i}'] = [(f, [(AZ, v)], None) for f, v in sine_keys(n, F, 4.0, -0.5*i)]
    for sl in 'LR': k[f'Wing1.{sl}'] = flap(sine_keys(n, F, 5.0), sl, side[sl])
    rk.add_clip(arm, 'Idle', F + 1, k)

    # Walk: 1.2 s loop, diagonal pairs, feet lifted on the forward swing
    n, F = 12, 36
    k = {'Hips': [(f, [], (0, 0, 0.08*v)) for f, v in sine_keys(n, F, 1.0, 0, 2)],
         'Chest': [(f, [(AZ, v)], None) for f, v in sine_keys(n, F, 3.0)],
         'Head': [(f, [(AX, v)], None) for f, v in sine_keys(n, F, 3.0, 0.5, 2)],
         'Jaw': [(1, [(AX, 6)], None), (F + 1, [(AX, 6)], None)]}
    for i in range(1, 6): k[f'Tail{i}'] = [(f, [(AZ, v)], None) for f, v in sine_keys(n, F, 6.0, -0.6*i)]
    for leg, ph in (('UpperArm.L', 0), ('Thigh.R', 0), ('UpperArm.R', math.pi), ('Thigh.L', math.pi)):
        k[leg] = [(f, [(AX, v)], None) for f, v in sine_keys(n, F, 18.0, ph)]
        low = leg.replace('UpperArm', 'LowerArm').replace('Thigh', 'Shin')
        k[low] = [(f, [(AX, -max(0.0, v))], None) for f, v in sine_keys(n, F, 20.0, ph + math.pi/2)]
    for sl in 'LR': k[f'Wing1.{sl}'] = flap(sine_keys(n, F, 4.0, 0, 2), sl, side[sl])
    rk.add_clip(arm, 'Walk', F + 1, k)

    # Roar: 2.5 s, plays once, starts and ends at rest
    F = 75
    def env(a, peak): return [(1, a*0), (14, a*0.6), (26, a), (52, a), (66, a*0.3), (F + 1, 0)]
    k = {'Neck2': [(f, [(AX, -v)], None) for f, v in env(10, 0)],
         'Head': [(f, [(AX, -v)], None) for f, v in env(24, 0)],
         'Jaw': [(f, [(AX, v)], None) for f, v in env(30, 0)],
         'Chest': [(f, [(AX, -v)], None) for f, v in env(5, 0)]}
    for sl in 'LR':
        k[f'Wing1.{sl}'] = [(f, [(AY, -v*side[sl])], None) for f, v in
                            [(1, 0), (14, 18), (24, -10), (34, 18), (44, -10), (54, 14), (66, 4), (F + 1, 0)]]
    rk.add_clip(arm, 'Roar', F + 1, k)

    # Fly: 1 s loop -- big wing beats, legs tucked back, tail streams
    n, F = 12, 30
    k = {'Hips': [(f, [], (0, 0, 0.25*v)) for f, v in sine_keys(n, F, 1.0, math.pi)]}
    for sl in 'LR':
        k[f'Wing1.{sl}'] = flap(sine_keys(n, F, 32.0), sl, side[sl])
        k[f'WingHand.{sl}'] = flap(sine_keys(n, F, 14.0, -0.8), sl, side[sl])
        k[f'UpperArm.{sl}'] = [(1, [(AX, 40)], None), (F + 1, [(AX, 40)], None)]
        k[f'Thigh.{sl}'] = [(1, [(AX, 45)], None), (F + 1, [(AX, 45)], None)]
    for i in range(1, 6): k[f'Tail{i}'] = [(f, [(AX, -3), (AZ, v)], None) for f, v in sine_keys(n, F, 3.0, -0.5*i)]
    rk.add_clip(arm, 'Fly', F + 1, k)


def pose_hero(arm):
    """A presentation pose: head turned to camera, jaw open, near wing opened toward the camera."""
    ad = arm.animation_data or arm.animation_data_create(); ad.action = None
    for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    def r(bn, *rots):
        from mathutils import Quaternion
        q = Quaternion()
        for ax, d in rots: q = rk.world_rot_to_local(arm.pose.bones[bn], ax, d) @ q
        arm.pose.bones[bn].rotation_quaternion = q
    r('Neck2', (AZ, -8)); r('Head', (AZ, -14), (AX, -6)); r('Jaw', (AX, 16))
    r('Wing1.R', (AZ, -30), (AY, 8)); r('Wing1.L', (AZ, -58), (AY, -16))
    for i, a in enumerate((8, 10, 12, 12, 10), 1): r(f'Tail{i}', (AZ, a))
    bpy.context.view_layer.update()


def game_meshes(ob, arm):
    """Body / Wings / Glow copies with palette UVs and one material each (Roblox: one texture per MeshPart)."""
    names = [m.name for m in ob.data.materials]
    lay = rk.palette_uvs(ob, names)
    cols = [bk.srgb(B.PAL[n]['color']) for n in names]
    img = rk.palette_image(NAME + '_Palette', cols, lay, os.path.join(OUT, NAME + '_Palette.png'))
    glow_ids = {names.index(n) for n in ('glow', 'glow_rim', 'eye')}
    bone_names = B.BONES
    fb = [0]*len(ob.data.polygons); ob.data.attributes['bone'].data.foreach_get('value', fb)
    wing_bones = {i for i, n in enumerate(bone_names) if n.startswith(('Wing1', 'Wing2', 'WingHand'))}
    parts = {
        'Body': lambda p: p.material_index not in glow_ids and fb[p.index] not in wing_bones,
        'Wings': lambda p: p.material_index not in glow_ids and fb[p.index] in wing_bones,
        'Glow': lambda p: p.material_index in glow_ids,
    }
    out = []
    for nm, pred in parts.items():
        g = rk.split_by(ob, f'{NAME}_{nm}', pred)
        m = bpy.data.materials.new(f'{NAME}_{nm}_Palette'); m.use_nodes = True
        nt = m.node_tree; bsdf = nt.nodes['Principled BSDF']
        tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img; tex.interpolation = 'Closest'
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        bsdf.inputs['Roughness'].default_value = 0.5
        if nm == 'Glow':
            nt.links.new(tex.outputs['Color'], bsdf.inputs['Emission Color']); bsdf.inputs['Emission Strength'].default_value = 2.0
        g.data.materials.clear(); g.data.materials.append(m)
        for p in g.data.polygons: p.material_index = 0
        for uvl in list(g.data.uv_layers):
            if uvl.name != 'Palette': g.data.uv_layers.remove(uvl)
        tris = sum(len(p.vertices) - 2 for p in g.data.polygons)
        print(f'{nm}: {tris} triangles')
        out.append(g)
    return out


def export(arm, meshes):
    for o in bpy.context.scene.objects: o.select_set(False)
    arm.select_set(True)
    for m in meshes: m.select_set(True)
    bpy.context.view_layer.objects.active = arm
    glb = os.path.join(OUT, NAME + '.glb'); fbx = os.path.join(OUT, NAME + '.fbx')
    bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_animations=True,
                              export_animation_mode='ACTIONS', export_apply=False, export_yup=True)
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
                             bake_anim_force_startend_keying=True, path_mode='COPY', embed_textures=True,
                             axis_forward='-Z', axis_up='Y', apply_scale_options='FBX_SCALE_ALL')
    return glb, fbx


def clip_sheet(arm, path, res=(420, 300)):
    from PIL import Image
    ad = arm.animation_data
    rows = []
    for tr in ad.nla_tracks:
        act = tr.strips[0].action; F = int(act.frame_range[1])
        ad.action = act
        tiles = []
        for f in [1 + round(i*(F - 1)/4) for i in range(5)]:
            bpy.context.scene.frame_set(f)
            fp = os.path.join(OUT, f'_c{len(tiles)}.png'); bk.render(fp); tiles.append(Image.open(fp).convert('RGB'))
            os.remove(fp)
        rows.append((tr.name, tiles))
    ad.action = None
    sheet = Image.new('RGB', (res[0]*5, res[1]*len(rows)), 'white')
    for r, (nm, tiles) in enumerate(rows):
        for c, t in enumerate(tiles): sheet.paste(t, (c*res[0], r*res[1]))
    sheet.save(path)


if __name__ == '__main__':
    prev = 'preview' in sys.argv[1:]
    k = B.build(); ob = B.scene(k)
    arm = rk.make_armature(NAME, bone_table())
    rk.skin(ob, arm, B.BONES)
    clips(arm)
    bpy.context.scene.render.fps = FPS
    meshes = game_meshes(ob, arm)
    ob.hide_set(True)
    glb, fbx = export(arm, meshes)
    print('exported', glb, fbx)
    ob.hide_set(False)
    gcol = bpy.data.collections.new('Game meshes (exported)'); bpy.context.scene.collection.children.link(gcol)
    for m in meshes:
        for c in m.users_collection: c.objects.unlink(m)
        gcol.objects.link(m); m.hide_render = True; m.hide_set(True)
    # posed hero render
    pose_hero(arm)
    B.hero(os.path.join(OUT, 'hero.png'), (768, 512) if prev else (1536, 1024), 24 if prev else 64)
    # frames from each clip, from a fixed 3/4 camera
    for pb in arm.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    B.clear_stage(); bk.stage(ground=True, sun_dir=(-0.6, -0.7, 0.75))
    bk.camera((-16, -21, 7.5), (0, -1.0, 4.4), lens=30)
    bk.setup_render(res=(420, 300), samples=8, bloom=False)
    clip_sheet(arm, os.path.join(OUT, 'clips.png'))
    # design file: render-quality model + rig + clips + stage (game meshes kept, hidden)
    B.clear_stage(); B.hero  # leave a clean stage with the hero camera for the user
    loc, tgt, lens = B.HERO_CAM
    bk.stage(ground=True, sun_dir=(-0.6, -0.7, 0.75), clouds_toward=V(tgt) - V(loc)); bk.camera(loc, tgt, lens=lens)
    bk.setup_render(res=(1536, 1024), samples=64)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, NAME + '.blend'))
