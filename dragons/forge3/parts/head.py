"""Head: boxy fire-dragon head pointing -Y (bones Head and Jaw).

Built from: a long square snout block, a face block whose front-outer chamfers carry the angry eyes,
a sloping cranium (horns/crest attach on top), heavy angled brow beams, diamond cheek plates flaring
back, a hinge block where the neck plugs in, a separate lower jaw (bone Jaw) opened a little over a
dark mouth block, cream teeth and dark nostrils.
Heights/lengths from the side concept, widths from the front concept.
"""
import math
from mathutils import Vector as V, Matrix as M
import blockkit as bk

S = M(((-1, 0, 0), (0, 1, 0), (0, 0, 1)))
R_PLAN = M(((0, 1, 0), (0, 0, 1), (1, 0, 0)))   # prism: local x -> Z (extrude), local (y, z) -> world (X, Y)

SNOUT_TIP_Y = -6.90
SNOUT_TOP = 6.96
UP_BOT_F, UP_BOT_B, UP_Y_B = 6.43, 6.60, -5.30   # upper-jaw lower edge at the tip / at UP_Y_B
JAW_F_Y, JAW_B_Y = -6.72, -4.62
JAW_TOP_F, JAW_TOP_B = 6.29, 6.60                # lower-jaw top at its front / back


def mir(R, s):
    return R if s > 0 else S @ R @ S


def up_bot(y):
    return UP_BOT_F + (y - SNOUT_TIP_Y) / (UP_Y_B - SNOUT_TIP_Y) * (UP_BOT_B - UP_BOT_F)


def jaw_top(y):
    return JAW_TOP_F + (y - JAW_F_Y) / (JAW_B_Y - JAW_F_Y) * (JAW_TOP_B - JAW_TOP_F)


def stud(K, p, n, size, mat, bone, h=0.07):
    n = V(n).normalized()
    up = V((0, 0, 1)) if abs(n.z) < 0.9 else V((0, 1, 0))
    K.box(V(p) + n * (h / 2 - 0.01), (size, h, size), R=bk.frame_from(n, up), mat=mat, bone=bone, bev=0.25,
          studs=False, solid=False)


def build(K, G):
    # ---- face block: chamfered front corners carry the eyes ----
    plan = [(0.36, -6.00), (0.86, -5.42), (0.95, -4.50), (-0.95, -4.50), (-0.86, -5.42), (-0.36, -6.00)]
    K.prism((0, 0, 6.95), R_PLAN, plan, 0.80, mat='red', bone='Head', bev=0.10,
            studs=dict(spacing=0.55, keep=0.45))
    # ---- cranium: sloping forehead, horns and crest sit on it ----
    K.frustum((0, -4.45, 7.40), (0, -5.85, 7.25), 1.40, 0.56, 0.90, 0.30, mat='red', bone='Head',
              bev=0.10, studs=False)
    # nose-bridge ridge from the snout up between the brows
    K.frustum((0, -6.62, 7.00), (0, -5.55, 7.42), 0.40, 0.14, 0.50, 0.30, mat='red', bone='Head',
              bev=0.25, studs=False)
    # raised nose pad on the snout top front
    K.box((0, -6.70, 6.99), (0.62, 0.24, 0.12), mat='red_hi', bone='Head', bev=0.3, studs=False)
    # ---- hinge / back-of-skull block: the neck plugs into its underside around the head pivot ----
    K.box((0, -5.00, 6.45), (1.60, 0.90, 0.60), mat='red_dk', bone='Head', bev=0.12,
          studs=dict(spacing=0.8, keep=1.0))

    # ---- snout: long square block, flat top, squared nose ----
    h0 = SNOUT_TOP - UP_BOT_B; h1 = SNOUT_TOP - UP_BOT_F
    K.frustum((0, UP_Y_B, SNOUT_TOP - h0 / 2), (0, SNOUT_TIP_Y, SNOUT_TOP - h1 / 2), 1.36, h0, 1.10, h1,
              mat='red', bone='Head', bev=0.16, studs=False)
    # dark mouth interior, shows through the gap between the jaws
    K.box((0, -5.65, 6.32), (0.86, 2.00, 0.36), mat='mouth', bone='Head', bev=0, studs=False)

    # ---- lower jaw (bone Jaw), opened a little ----
    K.frustum((0, JAW_B_Y, JAW_TOP_B - 0.27), (0, JAW_F_Y, JAW_TOP_F - 0.18), 1.30, 0.54, 0.98, 0.36,
              mat='red', bone='Jaw', bev=0.11, studs=False)
    # tongue / mouth floor on the jaw: hidden at rest, keeps the mouth dark when the jaw opens wide
    K.frustum((0, -4.90, jaw_top(-4.90) - 0.01), (0, -6.55, jaw_top(-6.55) - 0.01), 0.80, 0.06, 0.70, 0.06,
              mat='mouth', bone='Jaw', bev=0, studs=False, solid=False)

    for s in (1, -1):
        side(K, G, s)


def side(K, G, s):
    X = lambda x: x * s
    # ---- eye on the face chamfer: angry wedge (inner end low, outer-back end high) ----
    tc = V((0.50, 0.58, 0)).normalized()            # along the chamfer, front-inner -> back-outer
    n = V((0.58, -0.50, 0)).normalized()            # chamfer outward normal (forward-outward)
    R = M((n, tc, V((0, 0, 1)))).transposed()       # local x = n (extrude), y = along chamfer, z = up
    ch0 = V((0.36, -6.00, 0))                       # chamfer front-inner corner (plan)
    c = ch0 + tc * 0.39 + n * 0.03; c.z = 6.98
    eye = [(-0.30, 0.06), (0.22, 0.21), (0.30, 0.15), (0.26, -0.09), (0.0, -0.13)]
    K.prism((X(c.x), c.y, c.z), mir(R, s), eye, 0.12, mat='eye', bone='Head', bev=0.02, studs=False)
    rim = [(u * 1.18 + 0.01, v * 1.35) for u, v in eye]           # hot orange rim around the eye
    cr = c - n * 0.03
    K.prism((X(cr.x), cr.y, cr.z), mir(R, s), rim, 0.08, mat='glow_rim', bone='Head', bev=0, studs=False,
            solid=False)

    # ---- heavy brow: wedge plate along the chamfer, pointed overhang in front, rising back ----
    b = ch0 + tc * (-0.40) + n * 0.08; b.z = 7.12
    brow = [(0.0, 0.10), (0.14, -0.14), (1.30, 0.10), (1.38, 0.56), (0.55, 0.34)]
    Rb = M((n, tc, V((0, 0, 1)))).transposed() @ bk.rot('Y', -12)   # roll: top leans outward
    K.prism((X(b.x), b.y, b.z), mir(Rb, s), brow, 0.44, mat='red_hi', bone='Head', bev=0.05,
            studs=dict(spacing=0.6, keep=0.7))
    # brow continues straight back along the upper edge of the skull (horns / crest sit behind it)
    ridge = [(-5.62, 7.22), (-4.50, 7.40), (-4.50, 7.86), (-5.50, 7.64)]
    K.prism((X(0.86), 0, 0), mir(bk.rot('Y', -10), s), ridge, 0.34, mat='red', bone='Head', bev=0.05,
            studs=dict(spacing=0.6, keep=0.6))

    # ---- cheek plate: diamond flaring back ----
    out = [(X(0.93), -5.32, 6.98), (X(1.00), -4.74, 7.36), (X(1.25), -4.08, 7.02), (X(1.02), -4.70, 6.62)]
    piv = V((X(1.36), -4.74, 6.99))
    K.bipyramid(out, piv, (X(0.80), -4.74, 6.99), mat='red', bone='Head')
    a, b_ = V(out[0]), V(out[1])                     # stud on the upper-front outer facet
    fn = (a - piv).cross(b_ - piv).normalized()
    if fn.x * s < 0: fn = -fn
    stud(K, (piv + a + b_) / 3, fn, 0.15, 'red_hi', 'Head')

    # ---- dark mouth corner: the grin rises toward the back of the mouth ----
    corner = [(-0.32, -0.02), (0.30, 0.17), (0.30, -0.06)]
    K.prism((X(0.78), -5.56, 6.60), mir(bk.rot('Z', -40), s), corner, 0.06, mat='mouth', bone='Head', bev=0,
            studs=False)

    # ---- nostrils: dark slanted notches on the nose front and on the snout side ----
    K.box((X(0.25), SNOUT_TIP_Y - 0.005, 6.76), (0.20, 0.06, 0.12), R=mir(bk.rot('Y', 25), s),
          mat='mouth', bone='Head', bev=0, studs=False)
    K.box((X(0.565), -6.52, 6.75), (0.05, 0.18, 0.07), R=mir(bk.rot('X', -18), s),
          mat='mouth', bone='Head', bev=0, studs=False)

    # ---- teeth ----
    for y in (-6.55, -6.18, -5.82):
        zb = up_bot(y)
        K.spike((X(0.44), y, zb + 0.05), (X(0.44), y, zb - 0.17), 0.12, 0.12, mat='tooth', bone='Head')
    K.spike((X(0.42), -6.80, up_bot(-6.80) + 0.05), (X(0.42), -6.80, up_bot(-6.80) - 0.26), 0.15, 0.15,
            mat='tooth', bone='Head')   # fang
    K.spike((X(0.16), -6.84, up_bot(-6.84) + 0.05), (X(0.16), -6.84, up_bot(-6.84) - 0.15), 0.11, 0.11,
            mat='tooth', bone='Head')
    for y in (-6.38, -6.00, -5.64):
        zt = jaw_top(y)
        K.spike((X(0.45), y, zt - 0.05), (X(0.45), y, zt + 0.16), 0.11, 0.11, mat='tooth', bone='Jaw')
