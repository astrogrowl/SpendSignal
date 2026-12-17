"""BlockForge rig + export: armature, rigid skin, keyframed clips, palette texture, GLB/FBX/.blend.

Every block of a BlockForge model belongs to one part, and every part to one bone, so the skin is
rigid (weight 1.0, one bone per vertex): nothing stretches or tears when it moves.
"""
import bpy, bmesh, math, os
from mathutils import Vector as V, Matrix as M, Quaternion as Q, Euler


def make_armature(name, bones, scene=None):
    """bones: list of (name, head, tail, parent or None, roll_up_vector or None)."""
    sc = scene or bpy.context.scene
    arm = bpy.data.armatures.new(name + '_Rig'); ob = bpy.data.objects.new(name + '_Rig', arm)
    sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    for bn, h, t, par, up in bones:
        b = eb.new(bn); b.head = V(h); b.tail = V(t)
        if up is not None: b.align_roll(V(up))
        if par: b.parent = eb[par]; b.use_connect = False
        b.use_deform = bn != 'HumanoidRootPart'
    bpy.ops.object.mode_set(mode='OBJECT')
    arm.display_type = 'STICK'; ob.show_in_front = True
    return ob


def skin(mesh_ob, arm_ob, bone_names):
    me = mesh_ob.data
    fb = [0]*len(me.polygons); me.attributes['bone'].data.foreach_get('value', fb)
    vb = [None]*len(me.vertices)
    for p, b in zip(me.polygons, fb):
        for vi in p.vertices: vb[vi] = b
    groups = {}
    for vi, b in enumerate(vb):
        if b is None: continue
        bn = bone_names[b]
        if bn not in groups: groups[bn] = mesh_ob.vertex_groups.new(name=bn)
        groups[bn].add([vi], 1.0, 'REPLACE')
    mod = mesh_ob.modifiers.new('Armature', 'ARMATURE'); mod.object = arm_ob
    mesh_ob.parent = arm_ob
    return groups


def world_rot_to_local(pb, axis, deg):
    """Rotation about a world axis, expressed in the pose bone's own (rest) space."""
    B = pb.bone.matrix_local.to_3x3()
    R = M.Rotation(math.radians(deg), 3, V(axis))
    return (B.inverted() @ R @ B).to_quaternion()


def add_clip(arm_ob, name, frames, keys, loop=True):
    """keys: {bone: [(frame, [(world_axis, degrees), ...], location_offset_world or None), ...]}"""
    ad = arm_ob.animation_data or arm_ob.animation_data_create()
    act = bpy.data.actions.new(name); act.use_fake_user = True
    ad.action = act
    for pb in arm_ob.pose.bones:
        pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    for bn, kl in keys.items():
        pb = arm_ob.pose.bones[bn]
        for f, rots, loc in kl:
            q = Q()
            for ax, d in rots: q = world_rot_to_local(pb, ax, d) @ q
            pb.rotation_quaternion = q
            pb.keyframe_insert('rotation_quaternion', frame=f)
            if loc is not None:
                B = pb.bone.matrix_local.to_3x3()
                pb.location = B.inverted() @ V(loc)
                pb.keyframe_insert('location', frame=f)
    for pb in arm_ob.pose.bones:          # key every other bone at rest so clips never inherit a pose
        if pb.name in keys: continue
        pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
        for f in (1, frames):
            pb.keyframe_insert('rotation_quaternion', frame=f); pb.keyframe_insert('location', frame=f)
    for bn in keys:
        pb = arm_ob.pose.bones[bn]
        if not any(loc is not None for _, _, loc in keys[bn]):
            pb.location = (0, 0, 0)
            for f in (1, frames): pb.keyframe_insert('location', frame=f)
    try:
        act.use_frame_range = True
    except Exception: pass
    act.frame_range = (1, frames)
    # stash the clip on an NLA track so every exporter sees it
    tr = ad.nla_tracks.new(); tr.name = name
    st = tr.strips.new(name, 1, act); st.action_frame_end = frames
    tr.mute = True
    ad.action = None
    return act


def palette_uvs(mesh_ob, mat_names, cell=4):
    """One swatch per material in a tiny image; every face's UVs point at its material's swatch."""
    n = len(mat_names); cols = math.ceil(math.sqrt(n)); rows = math.ceil(n/cols)
    W, H = cols*cell, rows*cell
    me = mesh_ob.data
    uv = me.uv_layers.new(name='Palette')
    centers = []
    for i in range(n):
        cx, cy = i % cols, i // cols
        centers.append(((cx + 0.5)*cell/W, 1 - (cy + 0.5)*cell/H))
    for p in me.polygons:
        c = centers[p.material_index]
        for li in p.loop_indices: uv.data[li].uv = c
    return (cols, rows, cell, W, H)


def palette_image(name, colors_lin, layout, path):
    cols, rows, cell, W, H = layout
    img = bpy.data.images.new(name, W, H, alpha=False)
    px = [0.0]*(W*H*4)
    for i, c in enumerate(colors_lin):
        cx, cy = i % cols, i // cols
        for y in range(cell):
            for x in range(cell):
                X = cx*cell + x; Y = H - 1 - (cy*cell + y)
                k = (Y*W + X)*4; px[k:k+4] = [c[0], c[1], c[2], 1.0]
    img.pixels = px
    img.filepath_raw = path; img.file_format = 'PNG'; img.save()
    return img


def split_by(mesh_ob, name, face_pred):
    """Copy of mesh_ob with only the faces where face_pred(poly) is true (keeps modifiers/groups)."""
    ob = mesh_ob.copy(); ob.data = mesh_ob.data.copy(); ob.name = name; ob.data.name = name
    mesh_ob.users_collection[0].objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    keep = [face_pred(p) for p in ob.data.polygons]
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces, keep) if not k], context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(ob.data); bm.free()
    return ob
