"""Front legs: thick blocky pillars under the shoulders (bones UpperArm / LowerArm / Hand, .L and .R).

Frame: height 10, ground z=0, faces -Y, +X = creature LEFT. The LEFT leg is built in _leg(K, +1) and
mirrored (x -> -x, .L -> .R, glyphs flipped so the pair is mirror-symmetric).

Per leg, top to bottom:
  shoulder armour  big octagonal plate (octagon in the side view, tipped back 7 deg); meander (Greek-key)
                   glyph on the outer face, key glyph on an inlay panel on the front face     (UpperArm)
  upper arm        block tucked under the plate (only a thin band shows)                    (UpperArm)
  elbow            squared ring block, wider than arm and forearm                            (LowerArm)
  forearm          pillar with a big front-outer facet carrying a hook ('G') glyph; the facet
                   faces front-left so the glyph reads in the front, side and 3/4 views       (LowerArm)
  foot             wide red block with a chamfered front-top                                  (Hand)
  claws            3 black wedge toes in a row on the ground, the middle one to y -5.83      (Hand)
Measured on the concept: side view for lengths / heights, front view for widths (the concept views are
perspective renders: the near leg looks ~7-10 % bigger and ~25 px lower in the front view).

Pivots matching these blocks (the landmark joints sit ~0.9 further forward than the concept leg):
  shoulder (1.55, -3.97, 4.10)   elbow (1.87, -3.96, 2.55)   wrist (1.87, -4.05, 0.95)   (x -> -x for .R)
"""
import math
from mathutils import Matrix as M
import blockkit as bk

R_PLAN = M(((0, 1, 0), (0, 0, 1), (1, 0, 0)))   # prism: local x -> world Z (extrude), local (y, z) -> world (X, Y)

CX, CY = 1.87, -3.96      # leg column centre (guide sections + side concept forearm px 228-322)
TOE_Y = -5.84             # middle claw tip (landmark front_foot_L_toe_y -5.806, concept side px 155)


def _octagon(cy, cz, wy, hz, ch):
    """(y, z) outline of an octagon centred (cy, cz), full size wy x hz, corner chamfer ch."""
    y0, y1, z0, z1 = cy - wy / 2, cy + wy / 2, cz - hz / 2, cz + hz / 2
    return [(y0, z0 + ch), (y0, z1 - ch), (y0 + ch, z1), (y1 - ch, z1), (y1, z1 - ch), (y1, z0 + ch),
            (y1 - ch, z0), (y0 + ch, z0)]


def _rot2(pts, cy, cz, deg):
    """rotate (y, z) points about (cy, cz); positive deg tips the top toward the tail (+y)."""
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return [(cy + (y - cy) * c + (z - cz) * s, cz - (y - cy) * s + (z - cz) * c) for y, z in pts]


PLATE_C = (-3.97, 4.07)   # shoulder plate centre (y, z): side concept octagon px 210-350, py 525-650
PLATE_W, PLATE_H, PLATE_CH = 2.20, 1.96, 0.42
PLATE_X0, PLATE_X1 = 1.12, 2.62   # inner face sits in the torso's shoulder socket (x 0.98-1.78)
PLATE_TILT = 7            # the concept's octagon is tipped back a little


def _leg(K, sx):
    s = '.L' if sx > 0 else '.R'
    fl = sx < 0

    def X(x, y, z):
        return (x * sx, y, z)

    # ---- shoulder armour (UpperArm): octagonal plate, tipped back, meander glyph on the outer face ----
    px = (PLATE_X0 + PLATE_X1) / 2
    oct_ = _rot2(_octagon(PLATE_C[0], PLATE_C[1], PLATE_W, PLATE_H, PLATE_CH), PLATE_C[0], PLATE_C[1], PLATE_TILT)
    K.prism(X(px, 0, 0), None, oct_, PLATE_X1 - PLATE_X0, mat='red', bone='UpperArm' + s, bev=0.17, studs=True,
            glyph=dict(name='meander', dir=(sx, 0, 0), scale=0.54, angle=-PLATE_TILT * sx, width=0.13, flip=fl))
    # front face glyph: a block can carry one glyph, so it rides on a thin inlay panel (0.025 proud of the front
    # face, solid and sunk into the plate so the plate's own studs under it are culled)
    a = math.radians(PLATE_TILT); d = PLATE_W / 2 - 0.035
    pc = (PLATE_C[0] - d * math.cos(a), PLATE_C[1] + d * math.sin(a))
    K.box(X(px, pc[0], pc[1]), (1.10, 0.12, 0.82), R=bk.rot('X', -PLATE_TILT), mat='red', bone='UpperArm' + s,
          bev=0, studs=False,
          glyph=dict(name='key', dir=(0, -1, 0), scale=0.38, angle=0, width=0.12, flip=fl))

    # ---- upper arm (UpperArm): chunky block, top hidden in the plate ----
    K.box(X(1.85, -3.92, 3.20), (1.40, 1.44, 1.10), mat='red', bone='UpperArm' + s, bev=0, studs=True)

    # ---- elbow (LowerArm): squared ring, wider than arm and forearm ----
    K.box(X(1.87, -3.96, 2.52), (1.70, 1.64, 0.64), R=bk.rot('Y', -2 * sx), mat='red', bone='LowerArm' + s, bev=0.22,
          studs=True)

    # ---- forearm (LowerArm): plan prism with a big front-outer facet, leaning so the foot sits forward ----
    ch = 0.62
    plan = [(-0.80, -0.72), (0.80 - ch, -0.72), (0.80, -0.72 + ch), (0.80, 0.72), (-0.80, 0.72)]
    plan = [(x * sx, y) for x, y in plan]
    R = bk.rot('Y', -3 * sx) @ bk.rot('X', -6) @ R_PLAN
    K.prism(X(CX, CY - 0.07, 1.58), R, plan, 1.46, mat='red', bone='LowerArm' + s, bev=0.10, studs=True,
            glyph=dict(name='hook', dir=(0.707 * sx, -0.707, 0), scale=0.40, angle=0, width=0.12, flip=not fl))

    # ---- foot (Hand): wide block, chamfered front-top where the claws come out ----
    foot = [(-3.36, 0.0), (-5.06, 0.0), (-5.06, 0.50), (-4.64, 1.02), (-3.36, 1.02)]
    K.prism(X(CX, 0, 0), None, foot, 2.26, mat='red', bone='Hand' + s, bev=0.13, studs=True)

    # ---- claws (Hand): 3 black wedge toes in a row, the middle one a touch longer ----
    for cx, tip in ((CX - 0.75, TOE_Y + 0.16), (CX, TOE_Y), (CX + 0.75, TOE_Y + 0.16)):
        claw = [(-4.62, 0.0), (tip, 0.0), (tip + 0.10, 0.46), (-4.62, 0.80)]
        K.prism(X(cx, 0, 0), None, claw, 0.60, mat='black', bone='Hand' + s, bev=0.07, studs=False)


def build(K, G):
    for sx in (1, -1):
        _leg(K, sx)
