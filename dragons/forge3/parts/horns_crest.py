"""Horns + head crest (bone Head).

Two big faceted black horns (3 tapering bevelled segments + a pointed tip each, rising from the back of the
skull, sweeping back and curving up) and the red crest: a fan of back-swept frill blades behind each cheek,
a row of blades on the brow, a centre brow spike and two rear spikes over the back of the skull.
Built for the LEFT side (+X) and mirrored (x -> -x). Everything rides the Head bone and roots inside head.py's
cranium / ridge plates / face block (horn roots at (+-0.68, -4.95, 7.36)).

Horn tips at (+-1.30, -2.86, 9.66) ~ landmarks head_top_z: front, back and three-quarter concepts (relative to the
head, which sits ~62 px low in those views) and the guide agree on that height; the side concept draws the horns
~0.75 lower and shorter, so the side overlay shows the tips ~48 px high there (deliberate compromise).
The wing root block / upper arm (wings.py) sits right behind the head: the frill blades are routed above it and in
front of it (checked: no vertex of this part inside a wing / torso solid and vice versa).
"""
import math
from mathutils import Vector as V

BONE = 'Head'
STUD = 'red_hi'


def blade(K, base, tip, w, d, up=(0, 0, 1), roll=45.0, mat='red', stud=None, at=0.45, size=0.15):
    """four-sided pyramid; 'd' along 'up' (made perpendicular to the axis), 'w' across; rolled about the axis
    by 'roll' degrees so a ridge (not a flat face) runs along the visible side.
    stud: a direction; one small raised stud goes on the facet facing it, 'at' of the way to the tip."""
    base, tip = V(base), V(tip); ax = (tip - base).normalized()
    u = V(up); u = (u - ax * u.dot(ax)).normalized(); lat = ax.cross(u)
    r = math.radians(roll)
    u2 = u * math.cos(r) + lat * math.sin(r)
    pid = K.spike(base, tip, w, d, up=u2, mat=mat, bone=BONE)
    if stud is not None:
        # same corner layout as Kit.spike
        a = u2; b = ax.cross(a)
        cs = [a * sa * d / 2 + b * sb * w / 2 for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        best = None
        for i in range(4):
            c0, c1 = cs[i], cs[(i + 1) % 4]
            m = (c0 + c1) / 2
            n = (c1 - c0).cross(tip - (base + c0)).normalized()
            if n.dot(m) < 0: n = -n
            sc = n.dot(V(stud).normalized())
            if best is None or sc > best[0]: best = (sc, m, n, (c1 - c0).normalized())
        _, m, n, e1 = best
        p = base + (tip - base) * at + m * (1 - at)
        # kit point-studs: built at stud resolution (skipped with --nostuds, dropped if buried)
        K.point_jobs.append(dict(p=p, n=n, e1=e1, pid=pid, mat=STUD, bone=BONE, size=size, h=0.06))
    return pid


def _horn(K, s):
    X = lambda p: V((p[0] * s, p[1], p[2]))
    # centre-line joints, base buried in the cranium -> tip: flat at the root, curling up toward the tip
    J = [X(p) for p in ((0.68, -4.95, 7.36), (0.90, -4.28, 7.90), (1.18, -3.64, 8.36), (1.34, -3.18, 8.98),
                        (1.30, -2.86, 9.66))]
    # (w0, h0, w1, h1) per frustum segment; each next segment starts a bit thinner than the last one ends
    W = ((1.06, 0.88, 0.94, 0.80), (0.86, 0.72, 0.72, 0.60), (0.64, 0.54, 0.50, 0.44))
    st = dict(spacing=0.62, keep=1.0, size=0.17)
    for i, (w0, h0, w1, h1) in enumerate(W):
        a, b = J[i], J[i + 1]
        t = (b - a).normalized()
        a2 = a - t * (0.06 if i else 0.0)
        b2 = b + t * 0.06
        K.frustum(a2, b2, w0, h0, w1, h1, up=(0, 0, 1), mat='black', bone=BONE, bev=0.14, studs=st)
    # tip: four-sided point
    t = (J[4] - J[3]).normalized()
    d = (V((0, 0, 1)) - t * t.z).normalized()
    K.spike(J[3] - t * 0.04, J[4], 0.46, 0.40, up=d, mat='black', bone=BONE)


def _crest(K, s):
    X = lambda p: (p[0] * s, p[1], p[2])
    # cheek frill: diamond-section blades radiating back/out from behind the cheek
    # top two sweep back over the wing arm; the third runs back just above the wing root block; the lowest
    # points out/down in front of it, framing the jaw in the front view
    for base, tip, d, w in (((0.92, -4.72, 7.30), (1.96, -3.22, 7.52), 0.86, 0.62),
                            ((0.94, -4.66, 6.95), (2.05, -3.70, 6.82), 0.78, 0.58),
                            ((0.92, -4.60, 6.77), (1.68, -3.90, 6.72), 0.54, 0.42),
                            ((0.90, -4.92, 6.50), (1.70, -4.76, 5.96), 0.64, 0.50)):
        blade(K, X(base), X(tip), w, d, stud=(s * 0.6, 0.3, 1.0))
    # brow blades: leaning back, broad fore-aft, thinner laterally
    for base, tip, d, w in (((0.36, -6.10, 7.25), (0.48, -5.80, 8.12), 0.62, 0.42),
                            ((0.68, -5.70, 7.40), (0.92, -5.30, 8.10), 0.62, 0.42),
                            ((0.94, -5.30, 7.48), (1.30, -4.80, 7.98), 0.56, 0.40)):
        blade(K, X(base), X(tip), w, d, up=(0, 1, 0), roll=0.0)


def build(K, G):
    for s in (1, -1):
        _horn(K, s)
        _crest(K, s)
    # centre brow spike between the brows
    blade(K, (0, -5.70, 7.38), (0, -5.20, 8.42), 0.50, 0.50, up=(0, 1, 0))
    # rear spikes over the back of the skull, pointing back
    blade(K, (0, -4.75, 7.45), (0, -3.85, 8.05), 0.62, 0.62)
    blade(K, (0, -4.70, 6.95), (0, -3.80, 7.15), 0.60, 0.60)
