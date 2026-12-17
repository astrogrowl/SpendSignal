"""AI mesh -> symmetric, grounded, faceted low-poly + UVs.  Saves .npz (V,F,UV per corner) and .glb
usage: prep.py IN.glb OUT_STEM TARGET_TRIS"""
import bpy, bmesh, sys, numpy as np
from mathutils import Matrix, Vector
argv = sys.argv[1:]
src, stem, target = argv[0], argv[1], int(argv[2])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
bpy.context.view_layer.objects.active = obs[0]
for o in obs: o.select_set(True)
if len(obs) > 1: bpy.ops.object.join()
o = bpy.context.view_layer.objects.active
bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
me = o.data
V = np.array([v.co for v in me.vertices])
lo, hi = V.min(0), V.max(0)
H = hi[2] - lo[2]
# centre on x=0 mirror plane, ground at z=0, scale to height 1.0
me.transform(Matrix.Scale(1.0 / H, 4) @ Matrix.Translation(Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))))
bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
# symmetrize: keep -X half (creature's right), mirror to +X
bmesh.ops.symmetrize(bm, input=bm.verts[:] + bm.edges[:] + bm.faces[:], direction='X', dist=1e-4)
bm.to_mesh(me); bm.free()
import os
SM = int(os.environ.get('SMOOTH', '0'))
if SM:
    # volume-preserving (Taubin-style) smoothing: alternate shrink / inflate passes
    for i in range(SM):
        m = o.modifiers.new('s', 'SMOOTH'); m.factor = 0.6; m.iterations = 1
        bpy.ops.object.modifier_apply(modifier='s')
        m = o.modifiers.new('s', 'SMOOTH'); m.factor = -0.63; m.iterations = 1
        bpy.ops.object.modifier_apply(modifier='s')
PRE = int(os.environ.get('PRE', '0'))
if PRE:
    n0 = sum(len(p.vertices) - 2 for p in me.polygons)
    m = o.modifiers.new('pre', 'DECIMATE'); m.ratio = PRE / n0; m.use_symmetry = True; m.symmetry_axis = 'X'
    bpy.ops.object.modifier_apply(modifier='pre')
FACET = int(os.environ.get('FACET', '0'))
if FACET:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import facet, time
    t0 = time.time()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
    Vv = np.array([v.co for v in me.vertices]); Ff = np.array([list(p.vertices) for p in me.polygons])
    lab, prox, dd = facet.vsa(Vv, Ff, FACET, iters=int(os.environ.get('VSA_IT', '8')))
    Vn = facet.flatten(Vv, Ff, lab, prox, dd, max_move=float(os.environ.get('MAXMOVE', '0.015')))
    for i, v in enumerate(me.vertices): v.co = Vn[i]
    me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.symmetrize(bm, input=bm.verts[:] + bm.edges[:] + bm.faces[:], direction='X', dist=1e-4)
    bmesh.ops.dissolve_limit(bm, angle_limit=np.radians(float(os.environ.get('DISSOLVE', '3'))),
                             verts=bm.verts[:], edges=bm.edges[:], delimit=set())
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    print('facet', FACET, 'regions, tris now', len(me.polygons), round(time.time() - t0), 's', flush=True)
n0 = sum(len(p.vertices) - 2 for p in me.polygons)
m = o.modifiers.new('dec', 'DECIMATE'); m.decimate_type = 'COLLAPSE'
m.ratio = target / n0; m.use_symmetry = True; m.symmetry_axis = 'X'; m.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier='dec')
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.quads_convert_to_tris()
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.004, area_weight=0.0, correct_aspect=True)
bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
bpy.ops.object.mode_set(mode='OBJECT')
for p in me.polygons: p.use_smooth = False
V = np.array([v.co for v in me.vertices], np.float64)
F = np.array([list(p.vertices) for p in me.polygons], np.int64)
uvl = me.uv_layers.active.data
UV = np.array([[uvl[li].uv[:] for li in p.loop_indices] for p in me.polygons], np.float64)
np.savez(stem + '.npz', V=V, F=F, UV=UV)
bpy.ops.wm.save_as_mainfile(filepath=stem + '.blend')
print('tris', len(F), 'from', n0, 'bounds', V.min(0).round(3), V.max(0).round(3))
