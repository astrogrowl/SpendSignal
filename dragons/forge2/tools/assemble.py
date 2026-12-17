"""Put a texture on the prepped low-poly mesh and export GLB.  usage: assemble.py PREP.blend TEX.png OUT.glb"""
import bpy, sys
blend, tex, out = sys.argv[1:4]
glow = sys.argv[4] if len(sys.argv) > 4 else None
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
    bsdf.inputs['Emission Strength'].default_value = 2.5
o.data.materials.clear(); o.data.materials.append(mat)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=False)
print('OK', out)
