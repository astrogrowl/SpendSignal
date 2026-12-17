"""Decode saved Hunyuan3D-2mv latents into a mesh (no diffusion).
usage: hy_decode.py LATENT.pt OUT.glb OCTREE MODE DTYPE
  MODE: vanilla | hier      DTYPE: fp32 | bf16"""
import sys, time
sys.path.insert(0, '/root/hy3d/space')
import torch
from safetensors import safe_open
torch.set_num_threads(4)
lat_path, out, octree, mode, dt = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
dtype = torch.float32 if dt == 'fp32' else torch.bfloat16
import yaml
from hy3dgen.shapegen.pipelines import instantiate_from_config
from hy3dgen.shapegen.pipelines import export_to_trimesh
W = '/root/hy3d/w/hunyuan3d-dit-v2-mv-turbo'
cfg = yaml.safe_load(open(W + '/config.yaml'))
vae = instantiate_from_config(cfg['vae'])
sd = {}
with safe_open(W + '/model.fp16.safetensors', 'pt') as f:
    for k in f.keys():
        if k.startswith('vae.'):
            sd[k[4:]] = f.get_tensor(k)
vae.load_state_dict(sd)
vae.to(dtype=dtype).eval()
if mode == 'hier':
    vae.enable_flashvdm_decoder(enabled=True, adaptive_kv_selection=False, mc_algo='mc')
lat = torch.load(lat_path).to(dtype)
t0 = time.time()
with torch.inference_mode():
    z = vae(1. / vae.scale_factor * lat)
    out_m = vae.latents2mesh(z, bounds=1.01, mc_level=0.0, num_chunks=20000, octree_resolution=octree,
                             mc_algo='mc', enable_pbar=False)
mesh = export_to_trimesh(out_m)[0]
mesh.export(out)
print('OK', out, 'faces', len(mesh.faces), round(time.time() - t0), 's', flush=True)
