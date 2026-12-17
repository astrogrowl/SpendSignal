"""Side-by-side and outline overlay of a transparent render against a reference view on white.
usage: python3 compare.py ref.png render.png out.png"""
import sys
import numpy as np
from PIL import Image, ImageFilter
ref = Image.open(sys.argv[1]).convert('RGB'); ren = Image.open(sys.argv[2]).convert('RGBA')
ref = ref.resize(ren.size, Image.LANCZOS)
white = Image.new('RGBA', ren.size, (255, 255, 255, 255)); white.alpha_composite(ren); renw = white.convert('RGB')
r = np.asarray(ref).astype(int)
refmask = (np.abs(r - 255).sum(2) > 40)
renmask = np.asarray(ren)[:, :, 3] > 128
def edge(m):
    im = Image.fromarray((m*255).astype(np.uint8)); e = np.asarray(im.filter(ImageFilter.FIND_EDGES)) > 0
    return np.asarray(Image.fromarray((e*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0
ov = (r*0.45 + 255*0.55).astype(np.uint8)
ov[edge(refmask)] = (0, 90, 255); ov[edge(renmask)] = (230, 0, 0)
inter = (refmask & renmask).sum(); uni = (refmask | renmask).sum()
W, H = ren.size
out = Image.new('RGB', (W*3, H), 'white')
out.paste(ref, (0, 0)); out.paste(renw, (W, 0)); out.paste(Image.fromarray(ov), (2*W, 0))
out.save(sys.argv[3]); print('IoU %.3f' % (inter/uni))
