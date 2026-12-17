"""Belly: the orange segmented plates under the red body.

Frame: height 10, ground z=0, faces -Y, +X = creature LEFT; every block is symmetric about x=0 (nothing to mirror).

  chest stack   continues the neck's throat plates (A, B, C) down the chest front:
                D, E   chevron plates (flat top, V bottom) like the neck's, front face near vertical, 3 orange_hi
                       studs on the front and one on each side face                                     (Chest)
                F      the bottom plate: a trapezoid face leaning back ~45 deg (facing front-down), flat
                       bottom; turns the stack under the chest into the belly strip                     (Chest)
  belly strip   segmented orange blocks under the barrel from between the front legs back to the hips, one
                stud on each side face where the side view sees them; each reaches a little into the next
                so nothing gaps when the body bends                       (Chest / Spine / Hips by position)
Side concept for heights / lengths (px = 530.2 + 64.18*y, py = 849.14 - 64.18*z), front concept for widths
(px = 511.5 + 67.19*x).
"""
import math
from mathutils import Vector as V, Matrix as M


def _bev(size, a):
    return min(0.45, a / min(size))


STUD = dict(size=0.20, h=0.07, mat='orange_hi')


def _stud(K, pid, p, n, e1, bone, size=None):
    K.point_jobs.append(dict(p=V(p), n=V(n).normalized(), e1=V(e1), pid=pid, mat=STUD['mat'], bone=bone,
                             size=size or STUD['size'], h=STUD['h']))


def plate(K, bot, top, pts, depth, bone, a=0.09, front=(), side=None):
    """orange plate: outline 'pts' (lateral u, height v along the face) in the face plane through bot -> top
    ((y, z) of the face centre line at v=0 and at the top edge), extruded horizontally backward by 'depth'
    (sheared prism: top / bottom faces stay level). front = [(u, v)] studs on the front face, side = (v, depth
    fraction) for one stud on each side face (the outline's widest vertical-ish edge)."""
    b, t = V((0, bot[0], bot[1])), V((0, top[0], top[1]))
    v = (t - b).normalized()
    f = V((0, -1, 0)); u = V((1, 0, 0))
    R = M((f, u, v)).transposed()                 # local x -> forward (extrusion), y -> lateral, z -> along face
    c = b - f * (depth / 2)
    pid = K.prism(tuple(c), R, pts, depth, mat='orange', bone=bone, bev=a, studs=False)
    nf = u.cross(v)                               # front face normal
    for (su, sv) in front:
        _stud(K, pid, b + u * su + v * sv, nf, u, bone)
    if side is not None:
        sv, fr = side
        # widest point of the outline at height sv: walk the right-hand outline edges
        best = None
        for i in range(len(pts)):
            (u0, v0), (u1, v1) = pts[i], pts[(i + 1) % len(pts)]
            if u0 <= 0 and u1 <= 0: continue
            if (v0 - sv) * (v1 - sv) <= 0 and v0 != v1:
                k = (sv - v0) / (v1 - v0); uu = u0 + k * (u1 - u0)
                if best is None or uu > best[0]:
                    e = V((0, 0, 0)) + u * (u1 - u0) + v * (v1 - v0)
                    best = (uu, e)
        if best:
            uu, e = best
            for sg in (1, -1):
                n = e.cross(f).normalized()
                if n.x < 0: n = -n
                n = V((n.x * sg, n.y, n.z))
                p = b + v * sv + V((uu * sg, 0, 0)) - f * (depth * fr)
                _stud(K, pid, p, n, f, bone, size=0.18)
    return pid


def tplate(K, bot, pitch, pts, thick, bone, a=0.08, front=()):
    """orange plate tipped forward-down: front face through 'bot' ((y, z) of the face centre at v=0), face normal
    pitched 'pitch' deg below forward (0 = vertical face), outline 'pts' (lateral u, v up along the face), true
    rotation, extruded 'thick' back along the normal. front = [(u, v)] studs on the front face."""
    p = math.radians(pitch)
    n = V((0, -math.cos(p), -math.sin(p))); v = V((0, -math.sin(p), math.cos(p))); u = V((1, 0, 0))
    b = V((0, bot[0], bot[1]))
    R = M((n, u, v)).transposed()
    pid = K.prism(tuple(b - n * (thick / 2)), R, pts, thick, mat='orange', bone=bone, bev=a, studs=False)
    for (su, sv) in front:
        _stud(K, pid, b + u * su + v * sv, n, u, bone)
    return pid


# belly strip seams (y) and bones; side concept seams px 320 | 359 | 389 | 422 (y -3.27, -2.67, -2.20, -1.69)
SEAMS = [-5.00, -4.30, -3.75, -3.24, -2.70, -2.18, -1.66, -0.62, 0.38]
BONES = ['Chest', 'Chest', 'Chest', 'Spine', 'Spine', 'Hips', 'Hips', 'Hips']
STUDDED = [False, False, True, True, True, True, False, False]   # side faces seen between the legs
TOP, HW = 2.95, 0.92
OVL = 0.05


def _bottom(y):
    """orange bottom: z 2.14 under the chest -> 2.06 at the hips (meets the tail's first plate at 1.99)."""
    t = min(1.0, max(0.0, (y + 4.4) / 4.8))
    return 2.14 - 0.08 * t


def build(K, G):
    # ---- chest stack: D, E chevron plates (V tip, top edge tucked behind the plate above) ----
    # D: front near vertical at y -6.12 (side px 136-140 from py 546 to 618); top tucked behind neck plate C
    hD = 4.80 - 3.62
    plate(K, (-6.14, 3.62), (-6.02, 4.80), [(-0.95, hD), (-1.00, 0.28), (0.0, 0.0), (1.00, 0.28), (0.95, hD)],
          0.95, 'Chest', front=[(-0.60, 0.62), (0.0, 0.42), (0.60, 0.62)], side=(0.70, 0.45))
    # E: front at y -5.93 (side px 148-152, py 630-660), V tip z 2.82 (front py 671 / side py 668)
    hE = 3.82 - 2.82
    plate(K, (-5.95, 2.82), (-5.88, 3.82), [(-1.02, hE), (-1.06, 0.28), (0.0, 0.0), (1.06, 0.28), (1.02, hE)],
          0.95, 'Chest', front=[(-0.62, 0.55), (0.0, 0.36), (0.62, 0.55)], side=(0.60, 0.45))
    # F: the stack turns under: face tipped 30 deg (side front y -5.71 at z 2.76, -5.52 at 2.57), flat bottom edge
    # (half width 0.62, front view), sides flaring to 1.08; top edge tucked behind E's V
    tplate(K, (-5.48, 2.32), 30, [(-0.62, 0.0), (0.62, 0.0), (1.08, 0.66), (1.08, 0.80), (-1.08, 0.80),
                                  (-1.08, 0.66)], 0.95, 'Chest', front=[(-0.55, 0.40), (0.55, 0.40)])
    # G: tipped 62 deg, leads the stack into the belly strip (side front y -5.14 at z 2.20, -4.86 at 2.11)
    tplate(K, (-4.92, 2.12), 62, [(-0.86, 0.0), (0.86, 0.0), (0.66, 0.64), (-0.66, 0.64)], 0.85, 'Chest')
    # ---- belly strip ----
    for i in range(len(SEAMS) - 1):
        y0, y1 = SEAMS[i] - (OVL if i else 0.0), SEAMS[i + 1]
        yc = (y0 + y1) / 2; L = y1 - y0
        zb = _bottom(yc); h = TOP - zb
        pid = K.box((0, yc, zb + h / 2), (HW * 2, L, h), bev=_bev((HW * 2, L, h), 0.11), mat='orange',
                    bone=BONES[i], studs=False)
        if STUDDED[i]:
            for sg in (1, -1):
                _stud(K, pid, (sg * HW, (SEAMS[i] + y1) / 2, zb + 0.36), (sg, 0, 0), (0, 1, 0), BONES[i], size=0.18)
