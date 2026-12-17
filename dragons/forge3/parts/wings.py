"""Wings: chunky bat wings, red bones + orange studded membrane bays, black wrist claw, glyph plates.

Built LEFT (+X) in _wing(K, sx) and mirrored (x -> -x, .L -> .R, glyphs flipped).
Layout is measured in FRONT concept pixels (image-right wing = creature left): x, z come straight from the
front pixel, y from the guide's wing plane (normal ~(-0.72, 0.68, 0.14): the wing sweeps back ~45 deg) plus
small per-point offsets toward the side concept.

  root block      dark socket sunk into the torso yoke top under joints.wing_root_L         (Wing1)
  upper arm       thick block shoulder -> elbow, 'hook' glyph front, 'hook' inlay on back   (Wing1)
  forearm         elbow -> wrist knuckle                                                    (Wing2)
  knuckle         square plate at the top, 'spiral' glyph front, 'hook' inlay on the back;
                  black curved claw (3 pieces) rising forward-inward from its top           (Wing2)
  fingers F1-F3   F1 = leading-edge arc to the wing tip, F2 diagonal, F3 near vertical     (WingHand)
  membrane bays   arm|F3, F3|F2, F2|F1: thin orange panels, scalloped trailing edges       (WingHand)
Studs: rows of red studs along the bone faces (front + back, and on top of the leading edge) and a grid
of yellow studs on both faces of every membrane bay, placed explicitly (tune with the constants below).
"""
import math, random
import bmesh
from mathutils import Vector as V, Matrix as M
import blockkit as bk

SX, TX, TZ = 67.194, 511.52, 857.78          # front camera: px = TX + x*SX, py = TZ - z*SX
K0 = (3.30, -1.95, 9.10)                     # wing plane anchor (knuckle)
DY = 0.28                                    # whole-wing shift back toward the side concept
DZ_TOP, Z_LO, Z_HI = -0.25, 4.0, 9.0         # vertical squash toward the side concept: the top (knuckle) drops
                                             # 0.25, the finger tips (z ~4) stay where the front view puts them
NRM = V((-0.72, 0.68, 0.14)).normalized()    # wing plane normal (points back / inward)

# stud tuning (red bone studs: spacing along the bone, front / back / leading-edge top rows)
BONE_STUD = dict(size=0.26, h=0.07, sp_front=0.56, sp_back=0.80, sp_top=0.62)
MEMB_STUD = dict(size=0.30, h=0.06, sp=0.70, margin=0.37, margin_free=0.24, jit=0.12)
MEMB_T = 0.09                                # membrane thickness


def plane_y(x, z):
    return K0[1] + (0.72 * (x - K0[0]) - 0.14 * (z - K0[2])) / 0.68 + DY


def W(px, py, dy=0.0):
    """front-concept pixel of the left wing -> 3-D point on the wing plane (+ dy along y)."""
    x = (px - TX) / SX; z = (TZ - py) / SX
    z += DZ_TOP * min(1.0, max(0.0, (z - Z_LO) / (Z_HI - Z_LO)))
    return V((x, plane_y(x, z) + dy, z))


def _bev(dims, a):
    return min(0.45, a / min(dims))


def arc(a, c, b, n):
    """quadratic Bezier a -> b with control c, n interior points (excludes a and b)."""
    return [a * (1 - t) ** 2 + c * 2 * t * (1 - t) + b * t * t for t in (i / (n + 1) for i in range(1, n + 1))]


def star_pivot(pts):
    """a pivot from which the fan over the outline never folds (outline seen face-on from the front):
    best of a grid of candidates (max of the smallest signed fan-triangle area), y from the plane."""
    P = [(p.x, p.z) for p in pts]; n = len(P)
    xs = [p[0] for p in P]; zs = [p[1] for p in P]
    sgn = 1 if sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n)) > 0 else -1
    best, bq = None, -1e9
    for i in range(1, 24):
        for j in range(1, 24):
            cx = min(xs) + (max(xs) - min(xs)) * i / 24; cz = min(zs) + (max(zs) - min(zs)) * j / 24
            q = min(sgn * ((P[k][0] - cx) * (P[(k + 1) % n][1] - cz) - (P[(k + 1) % n][0] - cx) * (P[k][1] - cz))
                    for k in range(n))
            if q > bq: bq, best = q, (cx, cz)
    assert bq > 0, 'membrane outline is not star-shaped'
    dy = sum(p.y - plane_y(p.x, p.z) for p in pts) / n
    return V((best[0], plane_y(best[0], best[1]) + dy, best[1]))


def _inside(x, y, P, marg):
    """point in polygon P (2-D) and at least marg[i] from every edge i (edge i = P[i] -> P[i+1])."""
    n = len(P); ins = False
    for i in range(n):
        x0, y0 = P[i]; x1, y1 = P[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0): ins = not ins
        dx, dy = x1 - x0, y1 - y0; L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0, min(1, ((x - x0) * dx + (y - y0) * dy) / L2))
        if math.hypot(x - (x0 + t * dx), y - (y0 + t * dy)) < marg[i]: return False
    return ins


def membrane(K, pts, free, pv, nf, bone, rng, sx=1, thick=MEMB_T, st=MEMB_STUD):
    """closed fan panel centred on the outline (pts, pivot pv), plus a stud grid on both faces
    (all grid points on the front face, every other one on the back). free = indices of the free
    (trailing) edges, which keep a smaller stud margin than the edges running along the bones."""
    n = len(pts)
    bm = bmesh.new()
    top = [bm.verts.new(p + nf * thick / 2) for p in pts]; bot = [bm.verts.new(p - nf * thick / 2) for p in pts]
    pt, pb = bm.verts.new(pv + nf * thick / 2), bm.verts.new(pv - nf * thick / 2)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((pt, top[i], top[j])); bm.faces.new((pb, bot[j], bot[i]))
        if i in free:                # edge walls only where the panel edge is exposed (bone edges sit inside bones)
            bm.faces.new((top[j], top[i], bot[i], bot[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.normal_update()
    pid = K._place(bm, 'memb', bone, False, None, None)
    # stud grid in the panel plane: rows along world-up projected into the panel, alternate rows offset
    e2 = V((0, 0, 1)) - nf * nf.z; e2.normalize(); e1 = e2.cross(nf) * sx    # sx: mirror-symmetric grid
    c = sum(pts, V()) / n
    P2 = [((p - c).dot(e1), (p - c).dot(e2)) for p in pts]
    marg = [st['margin_free'] if i in free else st['margin'] for i in range(n)]
    xs = [q[0] for q in P2]; ys = [q[1] for q in P2]; sp = st['sp']
    row = 0; y = min(ys) + sp * 0.5; k = 0
    while y < max(ys):
        x = min(xs) + sp * (0.25 + 0.5 * (row % 2))
        while x < max(xs):
            jx = x + (rng.random() - 0.5) * 2 * st['jit']; jy = y + (rng.random() - 0.5) * 2 * st['jit']
            if _inside(jx, jy, P2, marg):
                q = c + e1 * jx + e2 * jy
                for i in range(n):
                    a, b = pts[i], pts[(i + 1) % n]
                    hit = bk._ray_tri(q - nf * 5, nf, pv, a, b)
                    if hit is None: continue
                    tn = (a - pv).cross(b - pv).normalized()
                    if tn.dot(nf) < 0: tn = -tn
                    for sg in ((1, -1) if k % 2 == 0 else (1,)):
                        K.point_jobs.append(dict(p=hit + tn * sg * thick / 2, n=tn * sg, e1=e1, pid=pid, mat='memb_stud',
                                                 bone=bone, size=st['size'], h=st['h']))
                    k += 1
                    break
            x += sp
        y += sp; row += 1
    return pid


def bay(*segs):
    """outline from segments; a segment ('free', pts) marks the edges into and along it as free."""
    pts, free = [], set()
    for kind, ps in segs:
        for k, p in enumerate(ps):
            if kind == 'free' and k > 0: free.add(len(pts) - 1)
            pts.append(p)
    return pts, free


def _wing(K, sx):
    s = '.L' if sx > 0 else '.R'
    fl = sx < 0

    def X(p):
        p = V(p); return V((p.x * sx, p.y, p.z))

    nf = X(-NRM)                     # front face direction of the wing (forward + outward)
    ctr = X(W(820, 420))             # middle of the wing, for "outward" tests

    def studrow(pid, p0, p1, h0, h1, n, sp, bone, t0=0.14, t1=0.9, size=None):
        """a row of red studs on a frustum face: centre line p0->p1 offset by h/2 along n."""
        L = (p1 - p0).length; m = max(1, int((t1 - t0) * L / sp + 0.5))
        for k in range(m):
            t = t0 + (t1 - t0) * (k + 0.5) / m
            p = p0 + (p1 - p0) * t + n * ((h0 + (h1 - h0) * t) / 2)
            K.point_jobs.append(dict(p=p, n=n, e1=(p1 - p0).normalized(), pid=pid, mat='red_hi', bone=bone,
                                     size=size or BONE_STUD['size'], h=BONE_STUD['h']))

    def bone_block(p0, p1, w0, h0, w1, h1, bone, a=0.1, mat='red', rows=('front', 'back'), up=None, glyph=None,
                   t0=0.14, t1=0.9):
        p0, p1 = X(p0), X(p1); L = (p1 - p0).length; b = bone + s
        pid = K.frustum(tuple(p0), tuple(p1), w0, h0, w1, h1, up=tuple(up or nf), bev=_bev((w0, h0, w1, h1, L), a),
                        mat=mat, bone=b, studs=False, glyph=glyph)
        if 'front' in rows: studrow(pid, p0, p1, h0, h1, nf, BONE_STUD['sp_front'], b, t0, t1)
        if 'back' in rows: studrow(pid, p0, p1, h0, h1, -nf, BONE_STUD['sp_back'], b, t0, t1)
        if 'top' in rows:            # outer edge (away from the membrane), in the wing plane
            t = (p1 - p0).normalized(); o = nf.cross(t).normalized()
            if o.dot((p0 + p1) / 2 - ctr) < 0: o = -o
            studrow(pid, p0, p1, w0, w1, o, BONE_STUD['sp_top'], b, t0, t1)
        return pid

    def tip(p0, p1, w, d, bone='WingHand', mat='red'):
        p0, p1 = X(p0), X(p1)
        return K.spike(tuple(p0), tuple(p1), w, d, up=tuple(nf), mat=mat, bone=bone + s)

    # ---------------- arm ----------------
    R0 = V((1.30, -3.97, 6.20))                             # joints.wing_root_L
    E = W(680, 382, -0.40)                                  # elbow
    Kn = W(735, 236)                                        # wrist knuckle centre
    # root block on the yoke top (bottom sinks into the yoke, z 5.72)
    K.box(tuple(X((1.32, -3.98, 6.06))), (0.90, 1.04, 0.70), mat='red_dk', bone='Wing1' + s, bev=0, studs=False)
    # upper arm (Wing1): thick, starts low on the shoulder (concept arm root ~z 5.9), glyph on the front face
    A0 = R0 + V((-0.05, -0.02, -0.30))
    A1e = E + (E - A0).normalized() * 0.34
    bone_block(A0, A1e, 1.00, 0.80, 0.86, 0.70, 'Wing1', 0.12,
               rows=(), glyph=dict(name='hook', dir=tuple(nf), scale=0.36, angle=0, width=0.13, flip=fl))
    # back face glyph (seen in the back view): thin inlay panel on the upper arm's back face
    am, ta = X((A0 + A1e) / 2), (X(A1e) - X(A0)).normalized()
    K.box(tuple(am - nf * 0.40), (0.74, 0.80, 0.05), R=bk.frame_from(ta, tuple(nf)), mat='red', bone='Wing1' + s,
          bev=0, studs=False, solid=False, glyph=dict(name='hook', dir=tuple(-nf), scale=0.31, angle=0, width=0.12,
                                                      flip=not fl))
    # forearm (Wing2)
    bone_block(E - (Kn - E).normalized() * 0.30, Kn, 0.80, 0.66, 0.68, 0.60, 'Wing2', 0.1, t0=0.22, t1=0.78)
    # knuckle plate (Wing2): square block in the wing plane, spiral glyph on the front face
    Rk = bk.frame_from(X((0.15, 0.0, 1.0)), tuple(nf))
    K.box(tuple(X(Kn)), (1.02, 1.0, 0.70), R=Rk, mat='red', bone='Wing2' + s, bev=_bev((1.0, 1.0, 0.7), 0.11),
          studs=False, glyph=dict(name='spiral', dir=tuple(nf), scale=0.38, angle=0, width=0.12, flip=fl))
    # back face spiral: thin inlay panel proud of the knuckle's back face
    K.box(tuple(X(Kn) - nf * 0.36), (0.78, 0.76, 0.06), R=Rk, mat='red', bone='Wing2' + s, bev=0,
          studs=False, solid=False, glyph=dict(name='hook', dir=tuple(-nf), scale=0.33, angle=0, width=0.11, flip=not fl))
    # black curved claw: thick base rising forward-inward from the knuckle top, hooked tip
    c0 = Kn + V((-0.15, -0.12, 0.30)); c1 = Kn + V((-0.52, -0.64, 0.84))
    c2 = Kn + V((-0.94, -1.06, 0.89)); ct = Kn + V((-1.30, -1.42, 0.70))
    bone_block(c0, c1 + (c1 - c0).normalized() * 0.12, 0.64, 0.60, 0.52, 0.48, 'Wing2', 0.08, mat='black', rows=(),
               up=(0, 0, 1))
    bone_block(c1, c2 + (c2 - c1).normalized() * 0.08, 0.50, 0.46, 0.38, 0.34, 'Wing2', 0.0, mat='black', rows=(),
               up=(0, 0, 1))
    tip(c2 - (c2 - c1).normalized() * 0.06, ct, 0.38, 0.34, bone='Wing2', mat='black')

    # ---------------- fingers (WingHand) ----------------
    # F1: leading-edge arc from the knuckle out and down to the wing tip (studs on its top edge too)
    f1 = [W(752, 226), W(836, 258), W(896, 330), W(929, 425), W(940, 516, 0.10)]
    bone_block(f1[0], f1[1] + (f1[1] - f1[0]).normalized() * 0.24, 0.62, 0.52, 0.60, 0.50, 'WingHand',
               rows=('front', 'back', 'top'), t0=0.3)
    bone_block(f1[1], f1[2] + (f1[2] - f1[1]).normalized() * 0.22, 0.60, 0.50, 0.56, 0.48, 'WingHand',
               rows=('front', 'back', 'top'))
    bone_block(f1[2], f1[3], 0.56, 0.48, 0.48, 0.44, 'WingHand', rows=('front', 'back', 'top'))
    tip(f1[3] - (f1[3] - f1[2]).normalized() * 0.05, f1[4], 0.48, 0.44)
    # F2: diagonal finger
    f2 = [W(748, 258), W(832, 545, 0.14), W(843, 607, 0.17)]
    bone_block(f2[0], f2[1], 0.58, 0.50, 0.50, 0.44, 'WingHand', t0=0.2)
    tip(f2[1] - (f2[1] - f2[0]).normalized() * 0.05, f2[2], 0.50, 0.44)
    # F3: near-vertical finger beside the forearm
    f3 = [W(730, 262), W(722, 505, 0.22), W(723, 555, 0.26)]
    bone_block(f3[0], f3[1], 0.58, 0.48, 0.50, 0.42, 'WingHand', t0=0.25)
    tip(f3[1] - (f3[1] - f3[0]).normalized() * 0.05, f3[2], 0.50, 0.42)

    # ---------------- membrane bays (WingHand) ----------------
    t3, t2, t1 = W(722, 540, 0.24), W(839, 590, 0.15), W(931, 458)
    B = V((1.42, -3.25, 5.05))                               # bay 0 meets the body side behind the shoulder
    A1 = R0 + (E - R0) * 0.40
    # bay 0: arm | F3 (trailing edge scallops from the F3 tip to the body)
    b0 = bay(('bone', [W(722, 268), W(722, 500, 0.22)]), ('free', [t3] + arc(t3, W(671, 463), B, 3) + [B]),
             ('bone', [A1, E, W(706, 300), W(716, 268)]))
    # bay 1: F3 | F2
    b1 = bay(('bone', [W(746, 262), W(790, 400, 0.07), W(832, 545, 0.14)]), ('free', [t2] + arc(t2, W(754, 435, 0.2), t3, 3) + [t3]),
             ('bone', [W(722, 500, 0.22), W(728, 268)]))
    # bay 2: F2 | F1
    b2 = bay(('bone', [W(760, 232), f1[1], f1[2], W(929, 425)]), ('free', [t1] + arc(t1, W(901, 368, 0.06), t2, 4) + [t2]),
             ('bone', [W(832, 545, 0.14), W(790, 400, 0.07), W(752, 262)]))
    rng = random.Random(23)
    for pts, free in (b0, b1, b2):
        pv = star_pivot(pts)
        membrane(K, [X(p) for p in pts], free, X(pv), nf, 'WingHand' + s, rng, sx)


def build(K, G):
    for sx in (1, -1):
        _wing(K, sx)
