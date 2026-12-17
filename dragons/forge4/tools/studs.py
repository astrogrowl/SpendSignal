"""Add raised, tapered cube studs to the painted body, Roblox-brick style.
Studs go on red / dark-red / orange areas (read from the material label texture), Poisson-spaced,
aligned to the surface; each stud is a 5-face tapered box (10 tris) in a lighter shade of its host.
usage: studs.py PREP.blend LABEL_TEX.png OUT.npz [spacing=0.034] [size=0.016] [max=900]"""
import bpy, sys, numpy as np, cv2
a = sys.argv[1:]
blend, labtex, out = a[0], a[1], a[2]
spacing = float(a[3]) if len(a) > 3 else 0.034
size = float(a[4]) if len(a) > 4 else 0.016
cap = int(a[5]) if len(a) > 5 else 900
bpy.ops.wm.open_mainfile(filepath=blend)
o = [x for x in bpy.data.objects if x.type == 'MESH'][0]; me = o.data
V = np.array([v.co for v in me.vertices]); F = np.array([list(p.vertices) for p in me.polygons])
uvl = me.uv_layers.active.data
UV = np.array([[uvl[li].uv[:] for li in p.loop_indices] for p in me.polygons])
N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); A = np.linalg.norm(N, axis=1) / 2
N /= (2 * A[:, None] + 1e-12)
tex = cv2.cvtColor(cv2.imread(labtex), cv2.COLOR_BGR2RGB).astype(int); T = tex.shape[0]
HOST = {(0xc8, 0x16, 0x1b): (0xe2, 0x2c, 0x28), (0x8c, 0x0a, 0x0e): (0xe2, 0x2c, 0x28), (0xf5, 0x78, 0x00): (0xff, 0xb0, 0x4a)}
rng = np.random.default_rng(7)
n = int(A.sum() / (spacing ** 2) * 3)
ft = rng.choice(len(F), n, p=A / A.sum())
r = rng.random((n, 2)); r[r.sum(1) > 1] = 1 - r[r.sum(1) > 1]
w = np.stack([1 - r.sum(1), r[:, 0], r[:, 1]], 1)
P = (V[F[ft]] * w[..., None]).sum(1); U = (UV[ft] * w[..., None]).sum(1)
px = np.clip((U[:, 0] * T).astype(int), 0, T - 1); py = np.clip(((1 - U[:, 1]) * T).astype(int), 0, T - 1)
col = tex[py, px]
keys = np.array(list(HOST.keys()))
host = np.argmin(np.abs(col[:, None] - keys[None]).sum(-1), 1)
ok = np.abs(col - keys[host]).sum(1) < 30
# keep away from material edges: require same label 0.6*size away in uv (approx via 3x3 texel check)
for dx, dy in ((4, 0), (-4, 0), (0, 4), (0, -4)):
    c2 = tex[np.clip(py + dy, 0, T - 1), np.clip(px + dx, 0, T - 1)]
    ok &= np.abs(c2 - col).sum(1) < 30
ok &= (N[ft, 2] > float(__import__('os').environ.get('STUD_NZ', '0.3'))) | (host == 2)   # plate tops; any side on orange
ok &= P[:, 2] > 0.04            # not at the floor
# only on broad plates: skip small faces (spikes, crest frills, horn tips) where studs read as noise
ok &= A[ft] >= np.quantile(A, float(__import__('os').environ.get('STUD_AREA_Q', '0.55')))
ok &= P[:, 0] <= 0              # one side only; mirrored below
# Poisson thinning
from scipy.spatial import cKDTree
idx = np.where(ok)[0]; rng.shuffle(idx)
keep = []; tree_pts = []
grid = {}
for i in idx:
    k = tuple((P[i] // spacing).astype(int))
    clash = False
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for j in grid.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                    if np.sum((P[j] - P[i]) ** 2) < spacing ** 2: clash = True; break
                if clash: break
            if clash: break
        if clash: break
    if not clash:
        keep.append(i); grid.setdefault(k, []).append(i)
    if len(keep) >= cap: break
keep = np.array(keep)
# build studs
SV, SF, SC = [], [], []
for i in keep:
    n_ = N[ft[i]]; t = np.cross(n_, [0, 0, 1.0])
    if np.linalg.norm(t) < 0.2: t = np.cross(n_, [1.0, 0, 0])
    t /= np.linalg.norm(t); b = np.cross(n_, t)
    s = size * rng.uniform(0.85, 1.15); h = s * 0.75; top = 0.72
    base = P[i] - n_ * s * float(__import__('os').environ.get('STUD_SINK', '0.6'))
    q = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    vb = [base + (t * x + b * y) * s for x, y in q]
    vt = [base + n_ * (h + s * float(__import__('os').environ.get('STUD_SINK', '0.6'))) + (t * x + b * y) * s * top for x, y in q]
    o0 = len(SV); SV += vb + vt
    SF += [[o0 + 4, o0 + 5, o0 + 6], [o0 + 4, o0 + 6, o0 + 7]]
    for e in range(4):
        a0, a1 = o0 + e, o0 + (e + 1) % 4
        SF += [[a0, a1, a1 + 4], [a0, a1 + 4, a0 + 4]]
    SC += [HOST[tuple(keys[host[i]])]] * 10
SV = np.array(SV); SF = np.array(SF); SC = np.array(SC, np.uint8)
# mirror studs that sit clearly off the centre line
ns = len(keep); cx = SV.reshape(ns, 8, 3)[:, :, 0].mean(1)
mir = np.where(cx < -size)[0]
MV = SV.reshape(ns, 8, 3)[mir].copy(); MV[..., 0] *= -1
MF = SF.reshape(ns, 10, 3)[mir][:, :, ::-1] - (mir[:, None, None] * 8) + (ns + np.arange(len(mir)))[:, None, None] * 8
SV = np.concatenate([SV, MV.reshape(-1, 3)]); SF = np.concatenate([SF, MF.reshape(-1, 3)])
SC = np.concatenate([SC, SC.reshape(ns, 10, 3)[mir].reshape(-1, 3)])
np.savez(out, V=SV, F=SF, C=SC)
# x-mirror check: studs are random, so mirror the -X half for symmetry
print('studs', len(SF) // 10, 'tris', len(SF))
