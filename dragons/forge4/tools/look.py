"""Render a GLB from front / left side / back / three-quarter, beside the concept views,
and score silhouette IoU per view.  usage: look.py MESH.glb OUT.png [yaw_deg]"""
import bpy, sys, os, math, numpy as np
from mathutils import Vector, Matrix
from PIL import Image
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
mesh_path, out = argv[0], argv[1]
yaw = float(argv[2]) if len(argv) > 2 else 0.0
VIEWS = os.environ.get('VIEWS') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fire', 'views')

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=mesh_path)
obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in obs)
# bounds in world
pts = np.array([o.matrix_world @ v.co for o in obs for v in o.data.vertices])
lo, hi = pts.min(0), pts.max(0)
c = (lo + hi) / 2
root = bpy.data.objects.new('root', None); bpy.context.scene.collection.objects.link(root)
for o in obs:
    if o.parent is None or o.parent.type != 'MESH':
        top = o
        while top.parent: top = top.parent
        top.parent = root
root.matrix_world = Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Translation(Vector((-c[0], -c[1], -lo[2])))
bpy.context.view_layer.update()
pts = np.array([o.matrix_world @ v.co for o in obs for v in o.data.vertices])
lo, hi = pts.min(0), pts.max(0)
size = float((hi - lo).max())
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'
has_tex = any(n.type == 'TEX_IMAGE' for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes)
sc.display.shading.color_type = 'TEXTURE' if has_tex else 'MATERIAL'
sc.display.shading.show_cavity = True
sc.render.resolution_x = sc.render.resolution_y = 512
sc.render.film_transparent = True
sc.view_settings.view_transform = 'Standard'
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'
mid = Vector(((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, (lo[2]+hi[2])/2))
# concept: creature faces the viewer in front.png. We assume model front = -Y after yaw.
dirs = {'front': Vector((0, -1, 0)), 'side': Vector((1, 0, 0)), 'back': Vector((0, 1, 0)),
        'threequarter': Vector((0.75, -1, 0.45)).normalized()}
def mask_of(img):
    a = np.asarray(img.convert('RGBA')).astype(np.float32)
    if a[..., 3].min() < 250: return a[..., 3] > 128
    return (np.abs(a[..., :3] - 255).sum(-1) > 40)
def fit(m):
    ys, xs = np.where(m)
    if len(xs) == 0: return np.zeros((256, 256), bool)
    crop = m[ys.min():ys.max()+1, xs.min():xs.max()+1]
    h, w = crop.shape; s = 230 / max(h, w)
    im = Image.fromarray(crop.astype(np.uint8)*255).resize((max(1,int(w*s)), max(1,int(h*s))))
    canvas = Image.new('L', (256, 256)); canvas.paste(im, ((256-im.width)//2, 256-13-im.height))
    return np.asarray(canvas) > 127
rows = []; scores = {}
for name, d in dirs.items():
    cam.data.ortho_scale = size * 1.1
    cam.location = mid + d * size * 3
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    p = f'/tmp/_look_{name}.png'; sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    r = Image.open(p).convert('RGBA')
    ref = Image.open(os.path.join(VIEWS, name + '.png')).convert('RGB')
    a, b = fit(mask_of(r)), fit(mask_of(ref))
    iou = (a & b).sum() / max(1, (a | b).sum()); scores[name] = round(float(iou), 3)
    bg = Image.new('RGBA', r.size, (255, 255, 255, 255)); bg.alpha_composite(r)
    ov = np.zeros((256, 256, 3), np.uint8) + 255
    ov[a & ~b] = (220, 40, 40); ov[b & ~a] = (40, 80, 220); ov[a & b] = (170, 170, 170)
    rows.append((ref.resize((512, 512)), bg.convert('RGB'), Image.fromarray(ov).resize((512, 512), Image.NEAREST)))
sheet = Image.new('RGB', (1536, 512 * len(rows)), 'white')
for i, (a, b, o) in enumerate(rows):
    sheet.paste(a, (0, i*512)); sheet.paste(b, (512, i*512)); sheet.paste(o, (1024, i*512))
sheet.save(out)
print('TRIS', tris, 'SIZE', [round(x, 3) for x in (hi-lo)], 'IOU', scores, 'MEAN', round(sum(scores.values())/4, 3))
