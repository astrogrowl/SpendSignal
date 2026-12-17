"""Back spikes: the row of red dorsal fins along x = 0, from the back of the neck over the back to the tail.

Frame: height 10, ground z=0, faces -Y, +X = creature LEFT. Every fin is symmetric about x = 0 (nothing to
mirror). Each fin is a curved, flat-faceted horn with a diamond cross-section: a front ridge (x = 0, convex
curve from the base front up to the tip), a rear ridge (x = 0, concave curve from the base rear up to the tip)
and two side ridges (x = +-w, tapering to the tip). In the side view the front / rear ridges give the concept's
shark-fin outline (tip leaning back, overhanging the next segment); from behind and above it reads as a solid
ridged chevron. The base is sunk into the block below; every fin is one solid on one bone.

Measured on the side concept (y = (px - 530.2) / 64.18, z = (849.14 - py) / 64.18): per fin the base front
where its front edge meets the body outline, the tip, and the base rear where its rear edge meets the body.
"""
import bmesh
from mathutils import Vector as V

STATIONS = (0.22, 0.48, 0.74)       # loft stations between the base (0) and the tip (1)
SIDE = 0.55                         # side ridge position between the front (0) and rear (1) ridges
STUD = dict(size=0.14, h=0.06, mat='red_hi')


def _perp(d):
    """(y, z) direction rotated +90 deg: for an edge running back-up this points forward-up."""
    return V((-d.y, d.x))


def _bez(a, c, b, t):
    return a * (1 - t) ** 2 + c * (2 * t * (1 - t)) + b * t * t


def fin(K, F, T, R, zs, hw, bone, sink=0.22, bulge=0.12, concave=0.10, stud=True):
    """F base front, T tip, R base rear as (y, z) on the x = 0 centre line, zs = surface height under the middle
    of the base, hw = half width at the base."""
    F, T, R = V(F), V(T), V(R)
    d = T - F
    cf = F + d * 0.5 + _perp(d).normalized() * (2 * bulge * d.length)        # front ridge: bulges forward-up
    d2 = T - R
    cr = R + d2 * 0.5 + _perp(d2).normalized() * (2 * concave * d2.length)   # rear ridge: pulled in (concave)
    Fs, Rs = F + V((-0.04, -sink)), R + V((0.02, -sink))                      # sunk base corners
    bm = bmesh.new()

    def vert(x, p):
        return bm.verts.new((x, p.x, p.y))
    rings = []
    # base ring: front / rear corners sunk, side corners at the base middle, just under the surface
    mid = Fs * (1 - SIDE) + Rs * SIDE
    mid = V((mid.x, zs - 0.10))
    rings.append((vert(0, Fs), vert(hw, mid), vert(0, Rs), vert(-hw, mid)))
    for t in STATIONS:
        f = _bez(F, cf, T, t); r = _bez(R, cr, T, t)
        m = f * (1 - SIDE) + r * SIDE; w = hw * (1 - t)
        rings.append((vert(0, f), vert(w, m), vert(0, r), vert(-w, m)))
    tip = vert(0, T)
    a = rings[0]
    bm.faces.new((a[0], a[1], a[2])); bm.faces.new((a[0], a[2], a[3]))
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j])); bm.faces.new((a[i], b[j], b[i]))
    a = rings[-1]
    for i in range(4):
        bm.faces.new((a[i], a[(i + 1) % 4], tip))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.normal_update()
    pid = K._place(bm, 'red', bone, True, None, None)
    if stud:
        # one small stud on each upper side facet (between the front ridge and the side ridge), like the concept
        t = 0.40
        f = _bez(F, cf, T, t); r = _bez(R, cr, T, t); m = f * (1 - SIDE) + r * SIDE; w = hw * (1 - t)
        for sx in (1, -1):
            pf, ps = V((0, f.x, f.y)), V((sx * w, m.x, m.y))
            # facet plane through the front ridge tangent and the side point
            tf = V((0, *(_bez(F, cf, T, t + 0.05) - _bez(F, cf, T, t - 0.05))))
            n = tf.cross(ps - pf).normalized()
            if n.x * sx < 0: n = -n
            p = pf * 0.42 + ps * 0.58
            K.point_jobs.append(dict(p=p, n=n, e1=tf.normalized(), pid=pid, mat=STUD['mat'], bone=bone,
                                     size=STUD['size'] * min(1.0, hw / 0.42), h=STUD['h']))
    return pid


# (base front (y, z), tip (y, z), base rear (y, z), surface z under the base middle, half width, bone, stud)
FINS = [
    # back of the neck: on the dorsal ramp's slope (flat top 6.78 to y -4.05, slope to (-3.40, 6.10))
    ((-4.04, 6.76), (-3.12, 6.86), (-3.70, 6.42), 6.59, 0.50, 'Neck2', True),
    ((-3.66, 6.40), (-2.86, 6.34), (-3.42, 6.10), 6.26, 0.46, 'Neck2', True),
    # shoulders: off the yoke's rear chamfer ((-3.60, 5.98) -> (-3.06, 5.30))
    ((-3.40, 5.74), (-2.56, 5.66), (-3.08, 5.32), 5.53, 0.50, 'Chest', True),
    # back between the wings: mid back 4.57, pelvis A 4.39, pelvis B 4.22, tail socket 4.05 -> 3.77
    ((-3.02, 4.55), (-2.12, 5.06), (-2.40, 4.55), 4.57, 0.58, 'Spine', True),
    ((-2.39, 4.51), (-1.50, 4.97), (-1.65, 4.39), 4.45, 0.58, 'Spine', True),
    ((-1.50, 4.39), (-0.63, 4.76), (-0.78, 4.33), 4.39, 0.58, 'Hips', True),
    ((-0.36, 4.20), (0.71, 4.45), (0.45, 3.80), 4.22, 0.56, 'Hips', True),
    # tail: S1 3.70, S2 3.31, S3 3.28, S4 3.07, S5 2.95, S6 2.88, S7 2.79
    ((0.67, 3.68), (1.82, 3.99), (1.50, 3.31), 3.70, 0.48, 'Tail1', True),
    ((1.82, 3.27), (2.85, 3.58), (2.60, 3.06), 3.28, 0.40, 'Tail2', True),
    ((2.85, 3.05), (3.75, 3.35), (3.58, 2.94), 2.95, 0.33, 'Tail3', False),
    ((3.97, 2.86), (4.70, 3.09), (4.60, 2.78), 2.79, 0.25, 'Tail4', False),
]


def build(K, G):
    for F, T, R, zs, hw, bone, st in FINS:
        fin(K, F, T, R, zs, hw, bone, stud=st)
