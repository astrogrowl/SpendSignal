"""Hunyuan3D-2mv (turbo) on CPU, several seeds in one process.
Saves each seed's latents (re-decodable later) and decodes with the fast hierarchical decoder.
usage: [VIEWS=dir] hy_mv.py OUT_DIR STEPS OCTREE GUIDE SEED [SEED ...]"""
import sys, os, time
sys.path.insert(0, '/root/hy3d/space')
import numpy as np, torch
from PIL import Image, ImageFilter
from scipy import ndimage
torch.set_num_threads(4)
out, steps, octree, guide = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
seeds = [int(s) for s in sys.argv[5:]]
VIEWS = os.environ.get('VIEWS') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fire', 'views')
os.makedirs(out, exist_ok=True)


def rgba(name, mirror=False):
    im = Image.open(os.path.join(VIEWS, name)).convert('RGB')
    if mirror:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    a = np.asarray(im).astype(int)
    m = (255 - a).max(-1) > 28
    m = ndimage.binary_fill_holes(ndimage.binary_opening(m, iterations=1))
    lab, n = ndimage.label(m)
    sz = ndimage.sum(m, lab, range(1, n + 1))
    m = np.isin(lab, 1 + np.where(sz > 0.002 * m.size)[0])
    al = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    im = im.convert('RGBA')
    im.putalpha(al)
    return im


imgs = {'front': rgba('front.png'), 'left': rgba('side.png'), 'back': rgba('back.png'),
        'right': rgba('side.png', True)}
from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
W = '/root/hy3d/w/hunyuan3d-dit-v2-mv-turbo'
t0 = time.time()
pipe = Hunyuan3DDiTFlowMatchingPipeline.from_single_file(
    W + '/model.fp16.safetensors', W + '/config.yaml', device='cpu', dtype=torch.bfloat16, use_safetensors=True)
pipe.vae.enable_flashvdm_decoder(enabled=True, adaptive_kv_selection=False, mc_algo='mc')
print('loaded', round(time.time() - t0), 's', flush=True)
for seed in seeds:
    tag = f'hymv_s{seed}_st{steps}_g{guide:g}'
    t0 = time.time()
    with torch.inference_mode():
        lat = pipe(image=imgs, num_inference_steps=steps, guidance_scale=guide, octree_resolution=octree,
                   generator=torch.Generator().manual_seed(seed), output_type='latent', enable_pbar=False)
    torch.save(lat.float().cpu(), os.path.join(out, tag + '.latent.pt'))
    t1 = time.time()
    with torch.inference_mode():
        mesh = pipe._export(lat, output_type='trimesh', octree_resolution=octree, num_chunks=20000,
                            enable_pbar=False)[0]
    p = os.path.join(out, f'{tag}_oc{octree}.glb')
    mesh.export(p)
    print('OK', p, 'faces', len(mesh.faces), 'diffusion', round(t1 - t0), 's', 'decode',
          round(time.time() - t1), 's', flush=True)
