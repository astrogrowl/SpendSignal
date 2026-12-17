"""Put a texture on the prepped low-poly mesh and export GLB.  usage: assemble.py PREP.blend TEX.png OUT.glb"""
import bpy, sys
blend, tex, out = sys.argv[1:4]
bpy.ops.wm.open_mainfile(filepath=blend)
o = [x for x in bpy.data.objects if x.type == 'MESH'][0]
mat = bpy.data.materials.new('Dragon'); mat.use_nodes = True
nt = mat.node_tree; bsdf = nt.nodes['Principled BSDF']
img = bpy.data.images.load(tex); img.pack()
tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img; tn.interpolation = 'Closest'
nt.links.new(tn.outputs['Color'], bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value = 0.8
o.data.materials.clear(); o.data.materials.append(mat)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=False)
print('OK', out)
