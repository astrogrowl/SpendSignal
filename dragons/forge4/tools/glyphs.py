"""Glowing glyphs from a detailed concept view onto a painted low-poly mesh.

The smooth views give clean colours but no glyphs. This takes the detailed three-quarter image,
fits an orthographic camera to it (silhouette IoU), finds the glowing yellow lines that sit on red
plates (not the yellow studs on the orange membranes), projects them onto every texel that view
sees, mirrors them to the other flank (the mesh is symmetric about x=0), and burns them into the
texture (yellow) and the glow mask.
usage: glyphs.py WORK.npz STEM IMAGE [T=2048]   (updates STEM_tex2.png and STEM_glow.png)
"""
import sys, os, json, numpy as np, cv2
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__))
npz, stem, img_path = sys.argv[1], sys.argv[2], sys.argv[3]
T = int(sys.argv[4]) if len(sys.argv) > 4 else 2048
d = np.load(npz); V, F, UV = d['V'], d['F'], d['UV']
FN = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
FN /= np.linalg.norm(FN, axis=1, keepdims=True) + 1e-12
GLY = np.array([0xff, 0xd4, 0x1c], np.uint8)


def raster(P2, Z, F, W, H, want_bary=False):
    zb = np.full((H, W), np.inf); fid = np.full((H, W), -1, np.int64)
    bary = np.zeros((H, W, 3)) if want_bary else None
    A, B, C = P2[F[:, 0]], P2[F[:, 1]], P2[F[:, 2]]
    x0 = np.clip(np.floor(np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0])).astype(int), 0, W - 1)
    x1 = np.clip(np.ceil(np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0])).astype(int), 0, W - 1)
    y0 = np.clip(np.floor(np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1])).astype(int), 0, H - 1)
    y1 = np.clip(np.ceil(np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1])).astype(int), 0, H - 1)
    for t in range(len(F)):
        if x1[t] < x0[t] or y1[t] < y0[t]: continue
        X, Y = np.meshgrid(np.arange(x0[t], x1[t] + 1) + 0.5, np.arange(y0[t], y1[t] + 1) + 0.5)
        a, b, c = A[t], B[t], C[t]
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-12: continue
        l0 = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / den
        l1 = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / den
        l2 = 1 - l0 - l1
        inside = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not inside.any(): continue
        z = l0 * Z[F[t, 0]] + l1 * Z[F[t, 1]] + l2 * Z[F[t, 2]]
        sub = zb[y0[t]:y1[t] + 1, x0[t]:x1[t] + 1]
        upd = inside & (z < sub); sub[upd] = z[upd]
        fid[y0[t]:y1[t] + 1, x0[t]:x1[t] + 1][upd] = t
        if want_bary:
            bary[y0[t]:y1[t] + 1, x0[t]:x1[t] + 1][upd] = np.stack([l0[upd], l1[upd], l2[upd]], -1)
    return zb, fid, bary


def basis(dv):
    dv = np.asarray(dv, float); dv /= np.linalg.norm(dv)
    f = -dv; r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); u = np.cross(r, f)
    return f, r, u


def proj(cam, P):
    f, r, u = basis(cam['d'])
    return np.stack([P @ r * cam['s'] + cam['tx'], -(P @ u) * cam['s'] + cam['ty']], -1), P @ f


def dirv(az, el):
    a, e = np.radians(az), np.radians(el)
    return np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])


# ---- concept image, silhouette, glyph mask
im = cv2.cvtColor(cv2.imread(img_path), cv2.COLOR_BGR2RGB)
H, W = im.shape[:2]
sil = (255 - im.astype(int)).max(-1) > 28
sil = ndimage.binary_fill_holes(ndimage.binary_opening(sil, iterations=1))
hsv = cv2.cvtColor(im, cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
h, s, v = hsv[..., 0] * 360 / 256, hsv[..., 1] / 255, hsv[..., 2] / 255
yellow = (h >= 42) & (h <= 68) & (s > 0.45) & (v > 0.82)
red = ((h < 16) | (h > 335)) & (s > 0.5)
lab, n = ndimage.label(yellow)
gmask = np.zeros_like(yellow)
for i, sl in enumerate(ndimage.find_objects(lab)):
    if sl is None: continue
    comp = lab[sl] == i + 1
    pad = tuple(slice(max(0, q.start - 6), q.stop + 6) for q in sl)
    cpad = np.zeros(lab[pad].shape, bool)
    cpad[sl[0].start - pad[0].start:sl[0].start - pad[0].start + comp.shape[0],
         sl[1].start - pad[1].start:sl[1].start - pad[1].start + comp.shape[1]] = comp
    ring = ndimage.binary_dilation(cpad, iterations=5) & ~ndimage.binary_dilation(cpad, iterations=1)
    if ring.sum() == 0: continue
    redfrac = red[pad][ring].mean()
    if redfrac > 0.45 and comp.sum() >= 12:
        gmask[sl] |= comp
gmask = ndimage.binary_dilation(gmask, iterations=1)
print('glyph pixels', int(gmask.sum()), flush=True)

# ---- fit the view's camera (orthographic, silhouette IoU on sampled surface points)
rng = np.random.default_rng(0)
area = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
ft = rng.choice(len(F), 300000, p=area / area.sum()); rr = rng.random((300000, 2)); rr[rr.sum(1) > 1] = 1 - rr[rr.sum(1) > 1]
SP = V[F[ft, 0]] + rr[:, :1] * (V[F[ft, 1]] - V[F[ft, 0]]) + rr[:, 1:] * (V[F[ft, 2]] - V[F[ft, 0]])
k = 4
ms = cv2.resize(sil.astype(np.uint8), (W // k, H // k), interpolation=cv2.INTER_AREA) > 0


def iou(cam):
    P2, _ = proj(cam, SP); P2 = P2 / k
    x = P2[:, 0].astype(int); y = P2[:, 1].astype(int)
    ok = (x >= 0) & (x < W // k) & (y >= 0) & (y < H // k)
    m = np.zeros(ms.shape, bool); m[y[ok], x[ok]] = True
    m = ndimage.binary_closing(m, iterations=1)
    return (m & ms).sum() / max(1, (m | ms).sum())


def fit(dv):
    f, r, u = basis(dv); x, y = V @ r, V @ u
    ys, xs = np.where(sil); s_ = (ys.max() - ys.min()) / (y.max() - y.min())
    cam = dict(d=list(map(float, dv)), s=float(s_), tx=float((xs.min() + xs.max()) / 2 - s_ * (x.min() + x.max()) / 2),
               ty=float(ys.max() + s_ * y.min()))
    best = iou(cam); steps = {'s': cam['s'] * 0.08, 'tx': 24.0, 'ty': 24.0}
    for it in range(6):
        improved = True
        while improved:
            improved = False
            for key in ('s', 'tx', 'ty'):
                for sg in (1, -1):
                    c2 = dict(cam); c2[key] += sg * steps[key]; sc = iou(c2)
                    if sc > best + 1e-4: cam, best, improved = c2, sc, True
        steps = {kk: vv * 0.5 for kk, vv in steps.items()}
    return cam, best


CJ = stem + '_glyphcam.json'
if os.path.exists(CJ):
    cam = json.load(open(CJ))
else:
    best = None
    for az in (25, 35, 45, 55):
        for el in (8, 16, 24):
            c, sc = fit(dirv(az, el))
            if best is None or sc > best[1]: best = (c, sc, az, el)
    cam, sc, az, el = best
    for daz, de in ((-4, 0), (4, 0), (0, -4), (0, 4)):
        c2, s2 = fit(dirv(az + daz, el + de))
        if s2 > sc: cam, sc = c2, s2
    cam['iou'] = float(sc); json.dump(cam, open(CJ, 'w'), indent=1)
print('camera iou', round(cam['iou'], 3), 'dir', np.round(cam['d'], 3), flush=True)

# ---- texels
uvp = np.stack([UV[..., 0] * T, (1 - UV[..., 1]) * T], -1).reshape(-1, 2)
_, tfid, tbary = raster(uvp, np.zeros(len(uvp)), np.arange(len(F) * 3).reshape(-1, 3), T, T, want_bary=True)
valid = tfid >= 0; fi = tfid[valid]; bb = tbary[valid]
P = (V[F[fi]] * bb[..., None]).sum(1); N = FN[fi]
P2v, Zv = proj(cam, V); zb, _, _ = raster(P2v, Zv, F, W, H)
fwd = -basis(cam['d'])[0]


def sample(Pq, Nq):
    P2, Z = proj(cam, Pq)
    xi = np.clip(P2[:, 0].astype(int), 0, W - 1); yi = np.clip(P2[:, 1].astype(int), 0, H - 1)
    inimg = (P2[:, 0] >= 0) & (P2[:, 0] < W) & (P2[:, 1] >= 0) & (P2[:, 1] < H)
    vis = inimg & (Z <= zb[yi, xi] + 0.012) & (Nq @ fwd > 0.2)
    return vis & gmask[yi, xi]


mir = np.array([-1.0, 1, 1])
g = sample(P, N) | sample(P * mir, N * mir)
img = np.zeros((T, T), bool); img[valid] = g
img = ndimage.binary_closing(img, iterations=1)
img = ndimage.gaussian_filter(img.astype(np.float32), 1.6) > 0.5        # smooth, less pixelated edges
print('glyph texels', int(img.sum()), flush=True)
tex = cv2.imread(stem + '_tex2.png'); glow = cv2.imread(stem + '_glow.png', cv2.IMREAD_GRAYSCALE)
# three-shade toy lighting on the flat materials: lighter tops, darker undersides
SH = {(0xc8, 0x16, 0x1b): ((0xe3, 0x2e, 0x28), (0x96, 0x0c, 0x10)),
      (0x8c, 0x0a, 0x0e): ((0xb0, 0x10, 0x14), (0x70, 0x06, 0x0a)),
      (0xf5, 0x78, 0x00): ((0xff, 0x9c, 0x1e), (0xcc, 0x58, 0x00)),
      (0xf2, 0x98, 0x10): ((0xff, 0xb4, 0x30), (0xc8, 0x70, 0x00)),
      (0x2c, 0x26, 0x2a): ((0x48, 0x40, 0x46), (0x1c, 0x18, 0x1b))}
nz = np.zeros((T, T), np.float32); nz[valid] = N[:, 2]
rgb = tex[..., ::-1].astype(int)
for base_c, (hi_c, lo_c) in SH.items():
    m = (np.abs(rgb - np.array(base_c)).sum(-1) < 12) & valid
    tex[m & (nz > 0.55)] = np.array(hi_c[::-1], np.uint8)
    tex[m & (nz < -0.35)] = np.array(lo_c[::-1], np.uint8)
tex[img] = GLY[::-1]; glow[img] = 255
cv2.imwrite(stem + '_tex2.png', tex); cv2.imwrite(stem + '_glow.png', glow)
cv2.imwrite(stem + '_glyphmask_img.png', (gmask * 255).astype(np.uint8))
print('OK glyphs', stem)
