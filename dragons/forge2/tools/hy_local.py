"""Run Hunyuan3D-2mv (turbo) locally on CPU from the four concept views.
usage: hy_local.py OUT_DIR SEED [STEPS=5] [OCTREE=384] [GUIDE=5.0]"""
import sys, os, time
sys.path.insert(0, '/root/hy3d/space')
import numpy as np, torch
from PIL import Image, ImageFilter
from scipy import ndimage
torch.set_num_threads(4)
out, seed = sys.argv[1], int(sys.argv[2])
steps = int(sys.argv[3]) if len(sys.argv) > 3 else 5
octree = int(sys.argv[4]) if len(sys.argv) > 4 else 384
guide = float(sys.argv[5]) if len(sys.argv) > 5 else 5.0
VIEWS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fire', 'views')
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
    im.save(os.path.join(out, 'in_' + ('mirror_' if mirror else '') + name))
    return im


imgs = {'front': rgba('front.png'), 'left': rgba('side.png'), 'back': rgba('back.png'),
        'right': rgba('side.png', True)}
from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
W = '/root/hy3d/w/hunyuan3d-dit-v2-mv-turbo'
t0 = time.time()
pipe = Hunyuan3DDiTFlowMatchingPipeline.from_single_file(
    W + '/model.fp16.safetensors', W + '/config.yaml', device='cpu', dtype=torch.bfloat16, use_safetensors=True)
print('loaded', round(time.time() - t0), 's', flush=True)
try:
    pipe.enable_flashvdm(mc_algo='mc')
    print('flashvdm on', flush=True)
except Exception as e:
    print('flashvdm off', repr(e)[:200], flush=True)
t0 = time.time()
with torch.inference_mode():
    mesh = pipe(image=imgs, num_inference_steps=steps, guidance_scale=guide, octree_resolution=octree,
                num_chunks=20000, generator=torch.Generator().manual_seed(seed), output_type='trimesh')[0]
print('generated', round(time.time() - t0), 's', 'faces', len(mesh.faces), flush=True)
p = os.path.join(out, f'hymv_s{seed}_st{steps}_oc{octree}.glb')
mesh.export(p)
print('OK', p, flush=True)
