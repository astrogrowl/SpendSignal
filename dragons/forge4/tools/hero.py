"""Hero render of a painted GLB on the Roblox stage.  usage: hero.py IN.glb OUT.png [az_deg=32] [el_deg=14] [res=1536]"""
import bpy, sys, math, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'blockforge', 'kit'))
import blockkit as K
from mathutils import Vector as V, Matrix
a = sys.argv[1:]
src, out = a[0], a[1]
az = float(a[2]) if len(a) > 2 else 32; el = float(a[3]) if len(a) > 3 else 14
res = int(a[4]) if len(a) > 4 else 1536
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
root = bpy.data.objects.new('root', None); bpy.context.scene.collection.objects.link(root)
for o in bpy.context.scene.objects:
    if o.parent is None and o is not root: o.parent = root
bpy.context.view_layer.update()
P = np.array([o.matrix_world @ v.co for o in obs for v in o.data.vertices])
lo, hi = P.min(0), P.max(0); H = hi[2] - lo[2]
S = 6.0 / H
root.matrix_world = Matrix.Scale(S, 4) @ Matrix.Translation(V((-(lo[0]+hi[0])/2, -(lo[1]+hi[1])/2, -lo[2])))
bpy.context.view_layer.update()
for o in obs:
    for p in o.data.polygons: p.use_smooth = False
sun = K.stage(ground=True, sky=True, sun_dir=(0.35, -1.0, 1.15), clouds_toward=(math.sin(math.radians(az)), -math.cos(math.radians(az))))
ext = (hi - lo) * S
tgt = V((0, 0, ext[2] * 0.48))
d = V((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
dist = max(ext) * float(os.environ.get('HERO_DIST', '1.8'))
K.camera(tgt + d * dist, tgt, lens=50)
K.setup_render(res=(res, int(res * 2 / 3)), samples=64, bloom=True)
bpy.context.scene.view_settings.exposure = float(os.environ.get('HERO_EXP', '-0.6'))
K.render(out)
print('OK', out)
