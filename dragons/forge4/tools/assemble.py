"""Put a texture on the prepped low-poly mesh and export GLB.  usage: assemble.py PREP.blend TEX.png OUT.glb"""
import bpy, sys
blend, tex, out = sys.argv[1:4]
glow = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != '-' else None
studs = sys.argv[5] if len(sys.argv) > 5 else None
bpy.ops.wm.open_mainfile(filepath=blend)
o = [x for x in bpy.data.objects if x.type == 'MESH'][0]
mat = bpy.data.materials.new('Dragon'); mat.use_nodes = True
nt = mat.node_tree; bsdf = nt.nodes['Principled BSDF']
img = bpy.data.images.load(tex); img.pack()
tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img; tn.interpolation = 'Closest'
nt.links.new(tn.outputs['Color'], bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value = 0.8
if glow:
    gi = bpy.data.images.load(glow); gi.pack(); gi.colorspace_settings.name = 'Non-Color'
    gn = nt.nodes.new('ShaderNodeTexImage'); gn.image = gi; gn.interpolation = 'Closest'
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 1.0
    nt.links.new(tn.outputs['Color'], mix.inputs['A']); nt.links.new(gn.outputs['Color'], mix.inputs['B'])
    nt.links.new(mix.outputs['Result'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = float(__import__('os').environ.get('GLOW', '1.3'))
o.data.materials.clear(); o.data.materials.append(mat)
o.name = 'Body'
if studs:
    import numpy as np
    d = np.load(studs); SV, SF, SC = d['V'], d['F'], d['C']
    cols = sorted({tuple(c) for c in SC}); n = len(cols)
    pim = bpy.data.images.new('StudPalette', n * 4, 4)
    px = np.zeros((4, n * 4, 4), np.float32)
    for i, c in enumerate(cols): px[:, i * 4:(i + 1) * 4, :3] = np.array(c) / 255; px[..., 3] = 1
    pim.pixels = px.ravel(); pim.filepath_raw = '/tmp/_studpal.png'; pim.file_format = 'PNG'; pim.save(); pim.pack()
    sm = bpy.data.meshes.new('Studs'); sm.from_pydata(SV.tolist(), [], SF.tolist()); sm.update()
    uv = sm.uv_layers.new(name='UVMap')
    ci = {c: i for i, c in enumerate(cols)}
    for f, poly in enumerate(sm.polygons):
        u = (ci[tuple(SC[f])] * 4 + 2) / (n * 4)
        for li in poly.loop_indices: uv.data[li].uv = (u, 0.5)
        poly.use_smooth = False
    so = bpy.data.objects.new('Studs', sm); bpy.context.scene.collection.objects.link(so)
    smat = bpy.data.materials.new('Studs'); smat.use_nodes = True
    st = smat.node_tree.nodes.new('ShaderNodeTexImage'); st.image = pim; st.interpolation = 'Closest'
    sb = smat.node_tree.nodes['Principled BSDF']; sb.inputs['Roughness'].default_value = 0.75
    smat.node_tree.links.new(st.outputs['Color'], sb.inputs['Base Color'])
    sm.materials.append(smat)
    print('studs mesh', len(SF), 'tris')
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=False)
print('OK', out)
