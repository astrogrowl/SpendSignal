"""G: the shared 3D guide + concept cameras, for part builders.

Frame: height 10, ground z=0, creature faces -Y, +X = creature's LEFT, symmetric about x=0.
Concept views (1024x1024 px): front, side (camera on the creature's left, head points image-left),
back, threequarter (front-left, slightly above). Pixel (px, py): x right, y down.

    import guide; G = guide.load()
    G.lm['joints']['shoulder_L']          # landmarks / joint positions (see guide/landmarks.json)
    G.project('front', [(x, y, z), ...])  # -> pixel coords in that concept image
    G.hit('side', px, py)                 # 3-D point where that concept pixel's ray first meets the guide (or None)
    G.through('front', px, py, 'side', px2, py2)  # 3-D point seen at pixel A in one view and pixel B in another
    G.pts_in(lo, hi)                      # guide vertices inside an axis-aligned box
    G.extent(lo, hi)                      # (min, max) of guide vertices inside the box
    G.section(axis, value)                # (N,2,3) segments where the guide crosses the plane axis=value
    G.color('front', px, py)              # concept RGB at a pixel
"""
import os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = os.path.join(HERE, '..', 'forge2', 'fire', 'views')


def _basis(dv):
    dv = np.asarray(dv, float); dv = dv / np.linalg.norm(dv)
    f = -dv; r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); u = np.cross(r, f)
    return f, r, u


class Guide:
    def __init__(self, d=os.path.join(HERE, 'guide')):
        z = np.load(os.path.join(d, 'guide.npz')); self.V, self.F = z['V'], z['F']
        self.cams = json.load(open(os.path.join(d, 'cams.json')))
        self.lm = json.load(open(os.path.join(d, 'landmarks.json')))
        self._bvh = None; self._img = {}

    def basis(self, view):
        return _basis(self.cams[view]['d'])

    def project(self, view, P):
        c = self.cams[view]; f, r, u = _basis(c['d']); P = np.atleast_2d(np.asarray(P, float))
        return np.stack([P @ r * c['s'] + c['tx'], -(P @ u) * c['s'] + c['ty']], -1)

    def ray(self, view, px, py):
        """origin (far in front, on the camera side) and unit direction into the scene for a concept pixel."""
        c = self.cams[view]; f, r, u = _basis(c['d'])
        p = ((px - c['tx']) / c['s']) * r + (-(py - c['ty']) / c['s']) * u
        return p - f * 50.0, f

    @property
    def bvh(self):
        if self._bvh is None:
            from mathutils.bvhtree import BVHTree
            self._bvh = BVHTree.FromPolygons([tuple(v) for v in self.V], [tuple(t) for t in self.F])
        return self._bvh

    def hit(self, view, px, py, which='first'):
        from mathutils import Vector
        o, d = self.ray(view, px, py)
        loc, n, i, dist = self.bvh.ray_cast(Vector(o), Vector(d), 200.0)
        if loc is None:
            return None
        if which == 'first':
            return np.array(loc)
        # 'mid': middle of the first solid span along the ray
        loc2, *_ = self.bvh.ray_cast(Vector(loc) + Vector(d) * 1e-3, Vector(d), 200.0)
        return (np.array(loc) + np.array(loc2)) / 2 if loc2 is not None else np.array(loc)

    def through(self, va, pxa, pya, vb, pxb, pyb):
        """closest point between the rays of pixel A (view va) and pixel B (view vb)."""
        o1, d1 = self.ray(va, pxa, pya); o2, d2 = self.ray(vb, pxb, pyb)
        w = o1 - o2; a, b, c = d1 @ d1, d1 @ d2, d2 @ d2; d, e = d1 @ w, d2 @ w
        den = a * c - b * b
        t1 = (b * e - c * d) / den if abs(den) > 1e-9 else 0; t2 = (a * e - b * d) / den if abs(den) > 1e-9 else 0
        return (o1 + t1 * d1 + o2 + t2 * d2) / 2

    def pts_in(self, lo, hi):
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        m = np.all((self.V >= lo) & (self.V <= hi), 1)
        return self.V[m]

    def extent(self, lo, hi):
        p = self.pts_in(lo, hi)
        return (p.min(0), p.max(0)) if len(p) else (None, None)

    def section(self, axis, value):
        ax = 'xyz'.index(axis) if isinstance(axis, str) else axis
        T = self.V[self.F]; s = T[:, :, ax] - value
        segs = []
        for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
            pass
        sign = s > 0
        cross = sign.any(1) & ~sign.all(1)
        T, s = T[cross], s[cross]
        out = []
        for tri, ss in zip(T, s):
            pts = []
            for a, b in ((0, 1), (1, 2), (2, 0)):
                if (ss[a] > 0) != (ss[b] > 0):
                    t = ss[a] / (ss[a] - ss[b]); pts.append(tri[a] + t * (tri[b] - tri[a]))
            if len(pts) == 2:
                out.append(pts)
        return np.array(out)

    def image(self, view):
        if view not in self._img:
            from PIL import Image
            self._img[view] = np.asarray(Image.open(os.path.join(VIEWS, view + '.png')).convert('RGB'))
        return self._img[view]

    def color(self, view, px, py):
        im = self.image(view); return im[int(np.clip(py, 0, 1023)), int(np.clip(px, 0, 1023))]


_G = None


def load():
    global _G
    if _G is None:
        _G = Guide()
    return _G
