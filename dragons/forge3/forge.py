"""Forge3 driver: build the dragon from part modules with the BlockForge kit, check it against the concept.

Each part lives in parts/<name>.py and defines   build(K, G)   adding blocks to the shared kit K
(blockforge/kit/blockkit.py) in the guide frame (G = guide.load(); height 10, faces -Y, +X = LEFT).

usage (always with /root/bvenv/bin/python):
  forge.py [--parts head,horns] [--overlay OUT.png] [--views front,side,back,threequarter]
           [--hero OUT.png --az 32 --el 14 --res 1280] [--turn OUT.png] [--blend OUT.blend] [--glb OUT.glb]
           [--nostuds] [--noghost]
--overlay: one row per concept view: concept | your blocks over the concept (concept dimmed) | blocks over the
           grey AI guide silhouette. Same pixels as the concept, so misplacements are measurable.
--hero:    Cycles render on the Roblox stage (sky, green baseplate).
--turn:    4 Workbench views (front-left, side, back-right, top) of the built parts.
Prints triangle counts per part and in total.
"""
import sys, os, glob, importlib.util, math, argparse, traceback
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'blockforge', 'kit'))
import bpy
from mathutils import Vector as V, Matrix
import blockkit as bk
import guide as guide_mod

PAL = {
    'red':       dict(color='#c8141a', rough=0.5),
    'red_hi':    dict(color='#e0302a', rough=0.45),
    'red_dk':    dict(color='#8e0a10', rough=0.55),
    'orange':    dict(color='#ff9a0e', rough=0.5),
    'orange_hi': dict(color='#ffb61f', rough=0.45),
    'memb':      dict(color='#ff8a0a', rough=0.55),
    'memb_stud': dict(color='#ffbf22', rough=0.5),
    'black':     dict(color='#3c3239', rough=0.55),
    'black_hi':  dict(color='#5a4c56', rough=0.5),
    'tooth':     dict(color='#ffe7b0', rough=0.4),
    'mouth':     dict(color='#4a0909', rough=0.7),
    'glow':      dict(color='#ffd21a', emit=2.4),
    'glow_rim':  dict(color='#ff6a00', emit=1.2),
    'eye':       dict(color='#ffe03a', emit=4.0),
}
STUD_DEFAULT = dict(spacing=0.62, keep=0.55, size=0.2)   # global stud density (integrator may tune)
STUD_MAT = {'red': 'red_hi', 'red_dk': 'red', 'orange': 'orange_hi', 'memb': 'memb_stud', 'black': 'black_hi'}
BONES = ['HumanoidRootPart', 'Hips', 'Spine', 'Chest', 'Neck1', 'Neck2', 'Head', 'Jaw',
         'Tail1', 'Tail2', 'Tail3', 'Tail4', 'Tail5']
for _s in 'LR':
    BONES += [f'UpperArm.{_s}', f'LowerArm.{_s}', f'Hand.{_s}', f'Thigh.{_s}', f'Shin.{_s}', f'Foot.{_s}',
              f'Wing1.{_s}', f'Wing2.{_s}', f'WingHand.{_s}']
ORDER = ['torso', 'belly', 'neck', 'head', 'horns', 'crest', 'front_legs', 'hind_legs', 'tail', 'back_spikes',
         'wing_arms', 'wing_membranes', 'glyphs']


def part_files(only=None):
    found = {os.path.splitext(os.path.basename(p))[0]: p for p in glob.glob(os.path.join(HERE, 'parts', '*.py'))
             if not os.path.basename(p).startswith('_')}
    names = [n for n in ORDER if n in found] + sorted(n for n in found if n not in ORDER)
    if only:
        names = [n for n in names if n in only]
    return [(n, found[n]) for n in names]


def build(only=None, studs=True):
    G = guide_mod.load()
    K = bk.Kit(PAL, BONES, seed=11)
    K.stud_mat = dict(STUD_MAT)
    _orig = K._place

    def _place(bm, mat, bone, solid, studs, tag, glyph=None):
        if studs is True:
            studs = dict(STUD_DEFAULT)
        elif isinstance(studs, dict):
            st = dict(STUD_DEFAULT); st.update(studs); studs = st
        return _orig(bm, mat, bone, solid, studs, tag, glyph)
    K._place = _place
    stats = []
    for name, path in part_files(only):
        f0 = len(K.Fs)
        try:
            spec = importlib.util.spec_from_file_location('part_' + name, path)
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            mod.build(K, G)
            tris = sum(len(f) - 2 for f in K.Fs[f0:])
            stats.append((name, tris)); print(f'PART {name}: {tris} tris', flush=True)
        except Exception:
            print(f'PART {name}: FAILED', flush=True); traceback.print_exc()
            del K.Fs[f0:], K.FM[f0:], K.FB[f0:], K.FP[f0:]
    f0 = len(K.Fs)
    if studs:
        K.resolve_studs()
    print(f'STUDS: {sum(len(f) - 2 for f in K.Fs[f0:])} tris', flush=True)
    mats = bk.make_materials(PAL)
    ob = K.to_object('Dragon', mats) if K.Fs else None
    total = sum(len(f) - 2 for f in K.Fs)
    print(f'TOTAL: {total} tris', flush=True)
    return ob, K, G, stats


def _cam_for(G, view, W=1024):
    c = G.cams[view]; f, r, u = G.basis(view)
    C0 = ((W / 2 - c['tx']) / c['s']) * r + ((c['ty'] - W / 2) / c['s']) * u
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        cam = bpy.data.objects.new('OCam', bpy.data.cameras.new('OCam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = W / c['s']; cam.data.clip_end = 500
    cam.location = V((C0 - f * 60).tolist())
    cam.rotation_euler = V(f.tolist()).to_track_quat('-Z', 'Y').to_euler()


def _workbench(res=1024, transparent=True):
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'MATERIAL'
    sc.display.shading.show_cavity = True; sc.display.shading.cavity_type = 'WORLD'
    sc.render.resolution_x = sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent; sc.view_settings.view_transform = 'Standard'


def _render(path):
    bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True)


def ghost(G, view):
    p = os.path.join(HERE, 'guide', f'ghost_{view}.png')
    if os.path.exists(p):
        return p
    hidden = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    for o in hidden: o.hide_render = True
    me = bpy.data.meshes.new('Ghost'); me.from_pydata(G.V.tolist(), [], G.F.tolist()); me.update()
    go = bpy.data.objects.new('Ghost', me); bpy.context.scene.collection.objects.link(go)
    gm = bpy.data.materials.new('ghost'); gm.diffuse_color = (0.72, 0.72, 0.74, 1); me.materials.append(gm)
    _workbench(); _cam_for(G, view); _render(p)
    bpy.data.objects.remove(go)
    for o in hidden: o.hide_render = False
    return p


def overlay(G, out, views, use_ghost=True):
    from PIL import Image, ImageDraw
    rows = []
    for v in views:
        gp = ghost(G, v) if use_ghost else None
        _workbench(); _cam_for(G, v); tmp = f'/tmp/_ov_{os.getpid()}_{v}.png'; _render(tmp)
        r = Image.open(tmp).convert('RGBA')
        con = Image.fromarray(G.image(v)).convert('RGBA')
        dim = Image.blend(con, Image.new('RGBA', con.size, (255, 255, 255, 255)), 0.55)
        a = dim.copy(); a.alpha_composite(Image.blend(Image.new('RGBA', r.size, (0, 0, 0, 0)), r, 0.85))
        b = Image.new('RGBA', con.size, (255, 255, 255, 255))
        if gp: b.alpha_composite(Image.open(gp).convert('RGBA'))
        b.alpha_composite(r)
        for im, lab in ((con, 'concept ' + v), (a, 'blocks over concept'), (b, 'blocks over AI guide')):
            ImageDraw.Draw(im).text((10, 10), lab, fill=(0, 0, 0, 255))
        rows.append((con, a, b))
    W = 1024
    sheet = Image.new('RGB', (W * 3, W * len(rows)), 'white')
    for i, (c, a, b) in enumerate(rows):
        sheet.paste(c.convert('RGB'), (0, i * W)); sheet.paste(a.convert('RGB'), (W, i * W)); sheet.paste(b.convert('RGB'), (2 * W, i * W))
    sheet = sheet.resize((sheet.width // 2, sheet.height // 2))
    sheet.save(out); print('OVERLAY', out, flush=True)


def turn(G, out):
    from PIL import Image
    _workbench(640)
    tiles = []
    for d in ((0.6, -1, 0.35), (1, 0, 0.1), (-0.6, 1, 0.35), (0.001, -0.15, 1)):
        dv = np.array(d, float); dv /= np.linalg.norm(dv)
        sc = bpy.context.scene
        cam = sc.camera or bpy.data.objects.new('TC', bpy.data.cameras.new('TC'))
        if sc.camera is None: sc.collection.objects.link(cam); sc.camera = cam
        cam.data.type = 'ORTHO'; cam.data.ortho_scale = 16
        cam.location = V((np.array([0, 0, 4.6]) + dv * 60).tolist())
        cam.rotation_euler = V((-dv).tolist()).to_track_quat('-Z', 'Y').to_euler()
        p = f'/tmp/_turn_{os.getpid()}_{len(tiles)}.png'; _render(p)
        bg = Image.new('RGBA', (640, 640), (255, 255, 255, 255)); bg.alpha_composite(Image.open(p).convert('RGBA'))
        tiles.append(bg.convert('RGB'))
    s = Image.new('RGB', (1280, 1280), 'white')
    for i, t in enumerate(tiles): s.paste(t, ((i % 2) * 640, (i // 2) * 640))
    s.save(out); print('TURN', out, flush=True)


def hero(out, az=32.0, el=14.0, res=1280):
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type == 'CAMERA': bpy.data.objects.remove(o)
    bk.stage(ground=True, sky=True, sun_dir=(0.35, -1.0, 1.15),
             clouds_toward=(math.sin(math.radians(az)), -math.cos(math.radians(az))))
    tgt = V((0, 0, 4.4))
    d = V((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)),
           math.sin(math.radians(el))))
    bk.camera(tgt + d * 34, tgt, lens=50)
    bk.setup_render(res=(res, int(res * 2 / 3)), samples=64, bloom=True)
    sc.view_settings.exposure = -0.4
    bk.render(out); print('HERO', out, flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--parts'); ap.add_argument('--overlay'); ap.add_argument('--views', default='front,side,back,threequarter')
    ap.add_argument('--hero'); ap.add_argument('--az', type=float, default=32); ap.add_argument('--el', type=float, default=14)
    ap.add_argument('--res', type=int, default=1280); ap.add_argument('--turn'); ap.add_argument('--blend'); ap.add_argument('--glb')
    ap.add_argument('--nostuds', action='store_true'); ap.add_argument('--noghost', action='store_true')
    a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    only = set(a.parts.split(',')) if a.parts else None
    ob, K, G, stats = build(only, studs=not a.nostuds)
    if a.overlay: overlay(G, a.overlay, a.views.split(','), not a.noghost)
    if a.turn: turn(G, a.turn)
    if a.blend: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend)); print('BLEND', a.blend)
    if a.glb: bpy.ops.export_scene.gltf(filepath=os.path.abspath(a.glb), export_format='GLB'); print('GLB', a.glb)
    if a.hero: hero(a.hero, a.az, a.el, a.res)
