"""Larger animation check: 4 frames per clip from the front-left, Workbench.  usage: clipview.py RIG.blend OUT.png"""
import bpy, sys, math, numpy as np
from mathutils import Vector as V
from PIL import Image
a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
bpy.ops.wm.open_mainfile(filepath=a[0]); out = a[1]
sc = bpy.context.scene
arm = [o for o in sc.objects if o.type == 'ARMATURE'][0]
meshes = [o for o in sc.objects if o.type == 'MESH']
sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'TEXTURE'
sc.render.resolution_x = sc.render.resolution_y = 420; sc.render.film_transparent = False
sc.world = sc.world or bpy.data.worlds.new('W')
cam = bpy.data.objects.new('C', bpy.data.cameras.new('C')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 11
d = V((0.75, -1.0, 0.35)).normalized(); cam.location = V((0, 0, 3.0)) + d * 40
cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
rows = []
for act in sorted(bpy.data.actions, key=lambda x: ['Idle', 'Walk', 'Roar', 'Fly'].index(x.name) if x.name in ['Idle', 'Walk', 'Roar', 'Fly'] else 9):
    arm.animation_data.action = act
    f0, f1 = [int(x) for x in act.frame_range]
    tiles = []
    for k in range(4):
        sc.frame_set(int(f0 + (f1 - f0) * k / 4))
        p = f'/tmp/_cv_{k}.png'; sc.render.filepath = p; bpy.ops.render.render(write_still=True)
        tiles.append(Image.open(p).convert('RGB'))
    rows.append((act.name, tiles))
W = 420
sheet = Image.new('RGB', (W * 4, W * len(rows)), 'white')
from PIL import ImageDraw
for i, (n, t) in enumerate(rows):
    for j, im in enumerate(t): sheet.paste(im, (j * W, i * W))
    ImageDraw.Draw(sheet).text((6, i * W + 6), n, fill=(0, 0, 0))
sheet.save(out); print('OK', out)
