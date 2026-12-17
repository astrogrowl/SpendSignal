"""Paint a low-poly mesh from the concept turnaround.
Fits an orthographic camera to each concept view (silhouette IoU), then for every texel picks
the view that sees it best (visible, facing, inside that view's silhouette), samples the colour,
snaps it to a palette measured from the concept, and cleans speckle.
usage: project.py WORK.npz OUT_STEM [T=2048]"""
import sys, os, json, numpy as np, cv2
from scipy import ndimage
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = os.environ.get('VIEWS') or os.path.join(HERE, '..', 'fire', 'views')
npz, stem = sys.argv[1], sys.argv[2]
T = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
d = np.load(npz); V, F, UV = d['V'], d['F'], d['UV']
FN = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
FN /= np.linalg.norm(FN, axis=1, keepdims=True) + 1e-12

def raster(P2, Z, F, W, H, want_bary=False):
    """P2: (N,2) pixel coords (x right, y down), Z depth (smaller = nearer)."""
    zb = np.full((H, W), np.inf); fid = np.full((H, W), -1, np.int64)
    bary = np.zeros((H, W, 3)) if want_bary else None
    A, B, C = P2[F[:, 0]], P2[F[:, 1]], P2[F[:, 2]]
    x0 = np.clip(np.floor(np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0])).astype(int), 0, W - 1)
    x1 = np.clip(np.ceil(np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0])).astype(int), 0, W - 1)
    y0 = np.clip(np.floor(np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1])).astype(int), 0, H - 1)
    y1 = np.clip(np.ceil(np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1])).astype(int), 0, H - 1)
    for t in range(len(F)):
        if x1[t] < x0[t] or y1[t] < y0[t]: continue
        xs = np.arange(x0[t], x1[t] + 1) + 0.5; ys = np.arange(y0[t], y1[t] + 1) + 0.5
        X, Y = np.meshgrid(xs, ys)
        a, b, c = A[t], B[t], C[t]
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-12: continue
        l0 = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / den
        l1 = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / den
        l2 = 1 - l0 - l1
        e = -1e-4
        inside = (l0 >= e) & (l1 >= e) & (l2 >= e)
        if not inside.any(): continue
        z = l0 * Z[F[t, 0]] + l1 * Z[F[t, 1]] + l2 * Z[F[t, 2]]
        sub = zb[y0[t]:y1[t] + 1, x0[t]:x1[t] + 1]
        upd = inside & (z < sub)
        sub[upd] = z[upd]
        fid[y0[t]:y1[t] + 1, x0[t]:x1[t] + 1][upd] = t
        if want_bary:
            bb = bary[y0[t]:y1[t] + 1, x0[t]:x1[t] + 1]
            bb[upd] = np.stack([l0[upd], l1[upd], l2[upd]], -1)
    return zb, fid, bary

def basis(dv):
    dv = np.asarray(dv, float); dv /= np.linalg.norm(dv)
    f = -dv; r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); u = np.cross(r, f)
    return f, r, u

def concept(name):
    im = cv2.cvtColor(cv2.imread(os.path.join(VIEWS, ('side' if name == 'side_r' else name) + '.png')), cv2.COLOR_BGR2RGB)
    if name == 'side_r': im = np.ascontiguousarray(im[:, ::-1])
    m = (255 - im.astype(int)).max(-1) > 28
    m = ndimage.binary_fill_holes(ndimage.binary_opening(m, iterations=1))
    lab, n = ndimage.label(m); sizes = ndimage.sum(m, lab, range(1, n + 1))
    m = np.isin(lab, 1 + np.where(sizes > 0.002 * m.size)[0])
    return im, m

def proj(cam, P):
    f, r, u = basis(cam['d'])
    return np.stack([P @ r * cam['s'] + cam['tx'], -(P @ u) * cam['s'] + cam['ty']], -1), P @ f

_rng = np.random.default_rng(0)
_area = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
_ft = _rng.choice(len(F), 600000, p=_area / _area.sum())
_r = _rng.random((600000, 2)); _r[_r.sum(1) > 1] = 1 - _r[_r.sum(1) > 1]
SP = V[F[_ft, 0]] + _r[:, :1] * (V[F[_ft, 1]] - V[F[_ft, 0]]) + _r[:, 1:] * (V[F[_ft, 2]] - V[F[_ft, 0]])

def iou_for(cam, mask_small, k):
    P2, _ = proj(cam, SP); P2 = P2 / k
    H, W = mask_small.shape
    x = P2[:, 0].astype(int); y = P2[:, 1].astype(int)
    ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
    m = np.zeros((H, W), bool); m[y[ok], x[ok]] = True
    m = ndimage.binary_closing(m, iterations=1)
    return (m & mask_small).sum() / max(1, (m | mask_small).sum())

def fit(dv, mask):
    k = 4; ms = cv2.resize(mask.astype(np.uint8), (mask.shape[1] // k, mask.shape[0] // k), interpolation=cv2.INTER_AREA) > 0
    f, r, u = basis(dv)
    x, y = V @ r, V @ u
    ys, xs = np.where(mask)
    s = (ys.max() - ys.min()) / (y.max() - y.min())
    cam = dict(d=list(map(float, dv)), s=float(s), tx=float((xs.min() + xs.max()) / 2 - s * (x.min() + x.max()) / 2),
               ty=float(ys.max() + s * y.min()))
    best = iou_for(cam, ms, k)
    steps = {'s': cam['s'] * 0.08, 'tx': 24.0, 'ty': 24.0}
    for it in range(7):
        improved = True
        while improved:
            improved = False
            for key in ('s', 'tx', 'ty'):
                for sgn in (1, -1):
                    c2 = dict(cam); c2[key] += sgn * steps[key]
                    sc = iou_for(c2, ms, k)
                    if sc > best + 1e-4: cam, best, improved = c2, sc, True
        steps = {kk: v * 0.5 for kk, v in steps.items()}
    return cam, best

def dirv(az, el):
    a, e = np.radians(az), np.radians(el)
    return np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])

def bilinear(im, P2):
    H, W = im.shape[:2]
    x = np.clip(P2[:, 0] - 0.5, 0, W - 1.001); y = np.clip(P2[:, 1] - 0.5, 0, H - 1.001)
    x0 = x.astype(int); y0 = y.astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    im = im.astype(np.float32)
    return (im[y0, x0] * (1 - fx) * (1 - fy) + im[y0, x0 + 1] * fx * (1 - fy)
            + im[y0 + 1, x0] * (1 - fx) * fy + im[y0 + 1, x0 + 1] * fx * fy)

cams = {}; ims = {}; masks = {}
USE = os.environ.get('PAINT_VIEWS', 'front,side,side_r,back').split(',')
for name in USE:
    ims[name], masks[name] = concept(name)
CJ = stem + '_cams.json'
if os.path.exists(CJ):
    cams = json.load(open(CJ))
else:
  for name, (az, el) in {'front': (0, 0), 'side': (90, 0), 'side_r': (270, 0), 'back': (180, 0)}.items():
      if name not in ims: continue
      cams[name], sc = fit(dirv(az, el), masks[name]); cams[name]['iou'] = sc; print(name, round(sc, 3), flush=True)
  best = None
  for az in ((25, 35, 45, 55) if 'threequarter' in ims else ()):
      for el in (8, 18, 28):
          c, sc = fit(dirv(az, el), masks['threequarter'])
          if best is None or sc > best[1]: best = (c, sc, az, el)
  if best is not None:
    c, sc, az, el = best
    for daz, de in ((-5, 0), (5, 0), (0, -5), (0, 5)):
        c2, s2 = fit(dirv(az + daz, el + de), masks['threequarter'])
        if s2 > sc: c, sc = c2, s2
    c['iou'] = sc; cams['threequarter'] = c; print('threequarter', round(sc, 3), 'dir', np.round(c['d'], 3), flush=True)
  json.dump(cams, open(CJ, 'w'), indent=1)

# ---- texel geometry
uvp = np.stack([UV[..., 0] * T, (1 - UV[..., 1]) * T], -1).reshape(-1, 2)
Fu = np.arange(len(F) * 3).reshape(-1, 3)
_, tfid, tbary = raster(uvp, np.zeros(len(uvp)), Fu, T, T, want_bary=True)
valid = tfid >= 0
fi = tfid[valid]; bb = tbary[valid]
P = (V[F[fi]] * bb[..., None]).sum(1); N = FN[fi]
print('texels', valid.sum(), flush=True)

pref = {'threequarter': 1.15, 'front': 1.0, 'side': 1.0, 'side_r': 1.0, 'back': 1.0}
score = np.full(len(P), -1.0); col = np.zeros((len(P), 3))
for name, cam in cams.items():
    im, m = ims[name], masks[name]
    H, W = m.shape
    P2v, Zv = proj(cam, V)
    zb, _, _ = raster(P2v, Zv, F, W, H)
    P2, Z = proj(cam, P)
    xi = np.clip(P2[:, 0].astype(int), 0, W - 1); yi = np.clip(P2[:, 1].astype(int), 0, H - 1)
    inimg = (P2[:, 0] >= 0) & (P2[:, 0] < W) & (P2[:, 1] >= 0) & (P2[:, 1] < H)
    vis = inimg & (Z <= zb[yi, xi] + 0.012)
    me = ndimage.binary_erosion(m, iterations=3)
    face = N @ (-basis(cam['d'])[0])
    ok = vis & me[yi, xi] & (face > 0.12)
    sc = np.where(ok, face * pref[name], -1)
    take = sc > score
    smp = bilinear(im, P2)
    col[take] = smp[take]; score[take] = sc[take]
    print(name, 'takes', int(take.sum()), flush=True)
got = score > 0
print('painted', got.mean().round(3), flush=True)
tree = cKDTree(P[got]); _, nn = tree.query(P[~got], k=1)
col[~got] = col[got][nn]

# ---- palette from concept pixels (Lab k-means)
px = np.concatenate([ims[n][masks[n]] for n in ims])[::7].astype(np.float32)
lab = cv2.cvtColor(px.reshape(-1, 1, 3) / 255, cv2.COLOR_RGB2Lab).reshape(-1, 3)
K = 11
_, lbl, cen = cv2.kmeans(lab, K, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 60, 0.2), 4, cv2.KMEANS_PP_CENTERS)
pal = (cv2.cvtColor(cen.reshape(-1, 1, 3), cv2.COLOR_Lab2RGB).reshape(-1, 3) * 255).clip(0, 255)
clab = cv2.cvtColor((col / 255).astype(np.float32).reshape(-1, 1, 3), cv2.COLOR_RGB2Lab).reshape(-1, 3)
L = np.argmin(((clab[:, None] - cen[None]) ** 2).sum(-1), 1)
img_l = np.full((T, T), -1, np.int64); img_l[valid] = L
# majority filter inside charts (removes speckle, keeps shapes)
votes = np.stack([cv2.boxFilter(((img_l == k) & valid).astype(np.float32), -1, (5, 5), normalize=False) for k in range(K)], -1)
img_l2 = np.where(valid, votes.argmax(-1), -1)
# pad charts outward
idx = ndimage.distance_transform_edt(~valid, return_distances=False, return_indices=True)
img_l3 = img_l2[idx[0], idx[1]]
tex = pal[img_l3].astype(np.uint8)
cv2.imwrite(stem + '_tex.png', cv2.cvtColor(tex, cv2.COLOR_RGB2BGR))
raw = np.zeros((T, T, 3), np.uint8); raw[valid] = col.astype(np.uint8); raw = raw[idx[0], idx[1]]
cv2.imwrite(stem + '_raw.png', cv2.cvtColor(raw, cv2.COLOR_RGB2BGR))
np.save(stem + '_pal.npy', pal)
print('palette', [('#%02x%02x%02x' % tuple(int(c) for c in p)) for p in pal])
