"""Semantic repaint: projected colours -> the concept's flat materials (+ glow mask).
usage: paint2.py RAW.png OUT_STEM"""
import sys, numpy as np, cv2
from scipy import ndimage
raw, stem = sys.argv[1], sys.argv[2]
im = cv2.cvtColor(cv2.imread(raw), cv2.COLOR_BGR2RGB)
hsv = cv2.cvtColor(im, cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
h, s, v = hsv[..., 0] * 360 / 256, hsv[..., 1] / 255, hsv[..., 2] / 255
MATS = [  # name, rgb, glow
    ('horn',    (0x2c, 0x26, 0x2a), 0),
    ('red',     (0xc8, 0x16, 0x1b), 0),
    ('darkred', (0x8c, 0x0a, 0x0e), 0),
    ('orange',  (0xf5, 0x78, 0x00), 0),
    ('yellow',  (0xff, 0xd4, 0x1c), 1),
    ('amber',   (0xf2, 0x98, 0x10), 0),
]
lab = np.full(h.shape, 1, np.int32)
reddish = (h < 14) | (h > 330)
lab[reddish & (v < 0.62)] = 2
lab[(h >= 14) & (h < 36)] = 3
lab[(h >= 36) & (h < 70)] = 5
lab[(h >= 49) & (h < 70) & (v > 0.8) & (s > 0.5)] = 4
lab[(s < 0.45) & (v < 0.78)] = 0
lab[(v < 0.36) & (s >= 0.45)] = 2
# majority filter then drop specks smaller than ~40 texels
K = len(MATS)
for it in range(2):
    votes = np.stack([cv2.boxFilter((lab == k).astype(np.float32), -1, (5, 5), normalize=False) for k in range(K)], -1)
    lab = votes.argmax(-1).astype(np.int32)
for k in range(K):
    cc, n = ndimage.label(lab == k)
    if n == 0: continue
    sz = ndimage.sum(np.ones_like(cc), cc, range(1, n + 1))
    small = np.isin(cc, 1 + np.where(sz < 40)[0])
    if small.any():
        others = np.where(small, -1, lab)
        idx = ndimage.distance_transform_edt(others < 0, return_distances=False, return_indices=True)
        lab = np.where(small, others[idx[0], idx[1]], lab)
pal = np.array([m[1] for m in MATS], np.uint8)
glow = np.array([m[2] for m in MATS], np.uint8)
cv2.imwrite(stem + '_tex2.png', cv2.cvtColor(pal[lab], cv2.COLOR_RGB2BGR))
cv2.imwrite(stem + '_glow.png', (glow[lab] * 255).astype(np.uint8))
print({MATS[k][0]: round(float((lab == k).mean()), 3) for k in range(K)})
