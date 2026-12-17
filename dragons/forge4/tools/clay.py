"""Clay render (flat-shaded, no texture) of one or more .blend/.glb meshes side by side, same camera.
usage: clay.py OUT.png az el FILE [FILE ...]"""
import bpy, sys, math, numpy as np
from mathutils import Vector as V
from PIL import Image
a = sys.argv[1:]; out = a[0]; az, el = float(a[1]), float(a[2]); files = a[3:]
tiles = []
for f in files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if f.endswith('.blend'):
        with bpy.data.libraries.load(f) as (src, dst): dst.objects = src.objects
        for o in dst.objects:
            if o and o.type == 'MESH': bpy.context.scene.collection.objects.link(o)
    else:
        bpy.ops.import_scene.gltf(filepath=f)
    obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    for o in obs:
        for p in o.data.polygons: p.use_smooth = False
    P = np.array([o.matrix_world @ v.co for o in obs for v in o.data.vertices]); lo, hi = P.min(0), P.max(0)
    tris = sum(len(p.vertices) - 2 for o in obs for p in o.data.polygons)
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'SINGLE'
    sc.display.shading.single_color = (0.8, 0.25, 0.2); sc.display.shading.show_cavity = False
    sc.render.resolution_x = sc.render.resolution_y = 640; sc.view_settings.view_transform = 'Standard'
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
    c = V(((lo + hi) / 2).tolist()); size = float((hi - lo).max())
    d = V((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = size * 1.12
    cam.location = c + d * size * 3; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = '/tmp/_clay.png'; bpy.ops.render.render(write_still=True)
    im = Image.open('/tmp/_clay.png').convert('RGB')
    from PIL import ImageDraw
    ImageDraw.Draw(im).text((8, 8), f'{f.split("/")[-1]}  {tris} tris', fill=(0, 0, 0))
    tiles.append(im)
s = Image.new('RGB', (640 * len(tiles), 640), 'white')
for i, t in enumerate(tiles): s.paste(t, (i * 640, 0))
s.save(out); print('OK', out)
