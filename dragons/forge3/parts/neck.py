"""Neck: short thick column from the chest (joints.neck_base) up into the head (joints.head_pivot).

Frame: height 10, ground z=0, faces -Y, +X = creature LEFT. Centre blocks + a LEFT side plate mirrored to the
right (x -> -x; glyph flipped so the pair is mirror-symmetric).

  throat plates  3 deep orange chevron plates (pentagon: flat top, V bottom; sheared prisms whose front face
                 leans back) stacked like shingles down the front of the neck, 2 orange_hi studs on the front
                 and one per side face                               (A under the jaw: Neck2; B, C: Neck1)
                 plate C's V tip is at (0, -6.10, 4.56); the belly part continues the stack below it
  side plates    red, outer face turned 20 deg toward the front, custom 'neck_jog' glyph (tall bar, step toward
                 the front, tall bar) on it                                                       (Neck1)
  cores          dark lower core sunk into the chest top / yoke front (Neck1), upper core up into the
                 head's hinge block (Neck2)
  dorsal ramp    red, studded, behind the head: flat top z 6.78 (y -4.62..-4.05) sloping to z 6.10 at y -3.40,
                 onto the yoke top (5.98); back spikes run along its top centre (x = 0)            (Neck2)
Side concept for heights / lengths (px = 530.2 + 64.18*y, py = 849.14 - 64.18*z),
front concept for widths (px = 511.5 + 67.19*x).
"""
from mathutils import Vector as V, Matrix as M
import blockkit as bk

# custom inlay seen on the neck side in the side / 3-4 concepts: a tall bar with a step toward the front
# (glyph x runs toward the tail on the left side, y up). Registered at import under a new name only; shifted
# toward the tail so the lower bar sits just in front of the torso yoke and the top bar rises above it.
bk.GLYPHS.setdefault('neck_jog', [[(0.36, 1.0), (0.36, 0.40), (-0.10, 0.24), (-0.10, -1.0)]])


def _bev(size, a):
    return min(0.45, a / min(size))


def B(K, c, s, a=0.14, **kw):
    return K.box(tuple(c), tuple(s), bev=_bev(s, a), **kw)


def F(K, p0, p1, w0, h0, w1, h1, a=0.14, **kw):
    L = (V(p1) - V(p0)).length
    return K.frustum(tuple(p0), tuple(p1), w0, h0, w1, h1, bev=_bev((w0, h0, w1, h1, L), a), **kw)


STUD = dict(size=0.20, h=0.07, mat='orange_hi')


def _stud(K, pid, p, n, e1, bone, size=None):
    K.point_jobs.append(dict(p=V(p), n=V(n).normalized(), e1=V(e1), pid=pid, mat=STUD['mat'], bone=bone,
                             size=size or STUD['size'], h=STUD['h']))


def throat_plate(K, bot, top, w_bot, w_top, depth, vee, bone, front=(-0.32, 0.32), front_h=0.5, side_h=0.5,
                 a=0.09):
    """orange chevron plate. bot / top = (y, z) of the front face centre line at the V tip and at the top edge
    (side view). Pentagon outline (front view): flat top (half width w_top), sides down to the V corners (half
    width w_bot), V tip at bot. The block is a sheared prism: the front face leans back like the concept's
    shingles while the extrusion stays horizontal, so top / bottom faces stay level (no drooping back corner).
    Studs are placed explicitly: on the front face at lateral fractions 'front' of the half width and height
    fraction front_h, and one on each side face at height fraction side_h (None = no side studs)."""
    b, t = V((0, bot[0], bot[1])), V((0, top[0], top[1]))
    v = (t - b).normalized(); L = (t - b).length
    f = V((0, -1, 0)); u = V((1, 0, 0))
    R = M((f, u, v)).transposed()                    # local x -> forward (extrusion), y -> lateral, z -> v
    pts = [(-w_top, L), (-w_bot, vee), (0.0, 0.0), (w_bot, vee), (w_top, L)]
    c = b - f * (depth / 2)
    pid = K.prism(tuple(c), R, pts, depth, mat='orange', bone=bone, bev=a, studs=False)
    nf = u.cross(v)                                  # front face normal (forward, tipped up)
    hv = vee + (L - vee) * front_h
    for k in front:
        _stud(K, pid, b + u * (k * (w_bot + (w_top - w_bot) * front_h)) + v * hv, nf, u, bone)
    if side_h is not None:
        hs = vee + (L - vee) * side_h; ws = w_bot + (w_top - w_bot) * side_h
        for sg in (1, -1):
            e = u * (sg * (w_top - w_bot)) + v * (L - vee)
            n = e.cross(f).normalized()
            if n.x * sg < 0: n = -n
            _stud(K, pid, b + u * (sg * ws) + v * hs - f * 0.24, n, f, bone, size=0.17)
    return pid


def _side(K, sx):
    fl = sx < 0

    def X(x, y, z):
        return (x * sx, y, z)
    # side plate: outer face turned 20 deg toward the front (normal (0.94, -0.34)) so the glyph reads in the side,
    # 3/4 and (edge-on) front views; its front edge (0.90, -5.20) makes the orange/red seam of the side view, its
    # back edge (1.14, -4.52) stops just in front of the wing root block (x >= 0.87 at y >= -4.50)
    n = V((0.94, -0.34, 0)); t = V((0.34, 0.94, 0)); fc = V((1.02, -4.86, 5.78))
    c = fc - n * 0.30
    B(K, X(c.x, c.y, c.z), (0.60, 0.72, 1.60), 0.12, R=bk.rot('Z', -20 * sx), mat='red', bone='Neck1',
      studs=True, glyph=dict(name='neck_jog', dir=(n.x * sx, n.y, 0), scale=0.66, angle=0, width=0.12, flip=fl))


def build(K, G):
    # ---- cores (hidden) ----
    # lower core: sinks into the chest top-front shelf (z 5.30) and the yoke front face (y -4.78)
    B(K, (0, -4.90, 5.55), (1.30, 0.90, 1.10), 0.14, mat='red_dk', bone='Neck1', studs=False)
    # upper core: rises into the head's hinge block underside (z 6.15, x +-0.8, y -5.45..-4.55)
    B(K, (0, -4.95, 6.20), (1.20, 0.80, 0.70), 0.14, mat='red_dk', bone='Neck2', studs=False)
    # ---- dorsal block behind the head: flat top under the crest's rear spikes, then a ramp down the back of the
    # neck onto the yoke top (5.98) so the dorsal line flows head -> neck -> shoulders ----
    K.prism((0, 0, 0), None, [(-4.62, 5.62), (-3.40, 5.62), (-3.40, 6.10), (-4.05, 6.78), (-4.62, 6.78)], 1.20,
            mat='red', bone='Neck2', bev=0.14, studs=True)
    # ---- throat plates, top (under the jaw) to bottom (over the chest top) ----
    throat_plate(K, (-5.70, 5.76), (-5.50, 6.28), 0.58, 0.50, 0.70, 0.16, 'Neck2', front=(), side_h=0.12)
    throat_plate(K, (-5.86, 5.18), (-5.60, 5.88), 0.70, 0.60, 0.72, 0.18, 'Neck1', front_h=0.45, side_h=0.45)
    throat_plate(K, (-6.10, 4.56), (-5.78, 5.30), 0.84, 0.72, 0.76, 0.20, 'Neck1', front_h=0.45, side_h=0.5)
    for sx in (1, -1):
        _side(K, sx)
