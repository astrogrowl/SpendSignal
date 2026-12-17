"""Hind legs: faceted octagonal hip armour, thigh/knee chunk, glyph shin, wide red foot, 3 black claws.

Frame: height 10, ground z=0, faces -Y, +X = creature LEFT. The LEFT leg is built in _leg(K, sx=+1)
and mirrored (x -> -x, .L -> .R, glyphs flipped so the pair is mirror-symmetric).

Per leg, top to bottom:
  hip armour   thick octagonal plate, outer face chamfered all round (faceted), 'S' glyph   (Thigh)
  thigh        hidden dark column from the hip socket down into the knee                   (Thigh)
  knee chunk   prism under the plate, its front-bottom cut away like the concept           (Thigh)
  shin         chunky block, 'G' hook glyph on the outer face, '2' glyph on the back       (Shin)
  foot         wide red block, chamfered toe-top and heel                                  (Foot)
  claws        3 black wedge toes on the ground, middle one longest                        (Foot)
Measured on the concept: side view for lengths / heights (hip plate px 422-545 x py 585-707, shin
px 470-568, foot px 443-572, claws to px 408), front view for widths (back view and the guide as
tie-breakers: the concept views are perspective renders and disagree by ~0.4 in x).
NOTE: the side concept puts the leg ~0.7 further back than the guide/landmarks (hip_L y -1.42,
hind_foot_L_toe_y -2.69); this part follows the concept (as do torso and front_legs).
"""
import math
import bmesh
from mathutils import Vector as V, Matrix as M
import blockkit as bk

S = M(((-1, 0, 0), (0, 1, 0), (0, 0, 1)))


def mir(R, s):
    return R if s > 0 else S @ R @ S


PLATE_C = (-0.73, 3.13)   # hip plate centre (y, z)
PLATE_TILT = 8            # top tipped toward the tail a little, like the concept
LEG_X = 2.64              # knee / shin column centre x (shin outer face x 3.34; front concept px ~747,
                          # back concept px ~313 -> compromise)
FOOT_X = 2.72             # foot / claw centre x (foot outer x 3.65, splayed outer claw ~3.8: the hind
                          # feet peek out past the front feet in the front view like the concept)


def _oct(yc, zc, hy, hz, k, tilt=0.0):
    """octagon (y, z) loop, half sizes hy/hz, corner cut k, rotated by tilt (deg, top toward +y)."""
    pts = [(-hy, -hz + k), (-hy + k, -hz), (hy - k, -hz), (hy, -hz + k),
           (hy, hz - k), (hy - k, hz), (-hy + k, hz), (-hy, hz - k)]
    a = math.radians(tilt); c, s = math.cos(a), math.sin(a)
    return [(yc + y * c + z * s, zc - y * s + z * c) for y, z in pts]


def octo_plate(K, sx, x0, x1, ch, loop, mat, bone, bev=0.05, studs=True, glyph=None):
    """thick octagonal armour plate from x0 (inner) to x1 (outer face); the outer face is pulled in by
    'ch' all round, so a ring of wide facets slopes from the plate sides to the flat outer face."""
    yc = sum(p[0] for p in loop) / len(loop); zc = sum(p[1] for p in loop) / len(loop)
    out = []
    for y, z in loop:
        dy, dz = y - yc, z - zc; L = (dy * dy + dz * dz) ** 0.5
        out.append((y - dy / L * ch * 1.15, z - dz / L * ch * 1.15))
    xm = x1 - ch * 0.75
    bm = bmesh.new()
    r0 = [bm.verts.new(V((x0 * sx, y, z))) for y, z in loop]
    r1 = [bm.verts.new(V((xm * sx, y, z))) for y, z in loop]
    r2 = [bm.verts.new(V((x1 * sx, y, z))) for y, z in out]
    n = len(loop)
    bm.faces.new(r0); bm.faces.new(r2)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
        bm.faces.new((r1[i], r1[j], r2[j], r2[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bev > 0:   # crisp bevel on the two visible rings only (keeps the triangle count down)
        ring = set(r1 + r2)
        es = [e for e in bm.edges if e.verts[0] in ring and e.verts[1] in ring
              and not ((e.verts[0] in r1) ^ (e.verts[1] in r1))]
        bmesh.ops.bevel(bm, geom=es, offset=bev, segments=1, affect='EDGES', profile=0.5, clamp_overlap=True)
    bm.normal_update()
    return K._place(bm, mat, bone, True, studs, None, glyph)


def taper_prism(K, sx, prof, x_in, x_lo, x_hi, mat, bone, bev=0.1, studs=True, glyph=None):
    """(y, z) profile extruded along x from x_in (inner) to an outer face that leans in toward the top:
    outer x = x_lo at the profile's lowest z, x_hi at its highest z (planar, so it reads as one facet)."""
    zs = [z for _, z in prof]; z0, z1 = min(zs), max(zs)
    bm = bmesh.new()
    a = [bm.verts.new(V((x_in * sx, y, z))) for y, z in prof]
    b = [bm.verts.new(V(((x_lo + (x_hi - x_lo) * (z - z0) / (z1 - z0)) * sx, y, z))) for y, z in prof]
    n = len(prof)
    bm.faces.new(a); bm.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bev > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=1, affect='EDGES', profile=0.5, clamp_overlap=True)
    bm.normal_update()
    return K._place(bm, mat, bone, True, studs, None, glyph)


def _leg(K, sx):
    sd = 'L' if sx > 0 else 'R'
    fl = sx < 0

    def X(x, y, z):
        return (x * sx, y, z)

    # ---- hip armour (Thigh): side concept octagon px 422-545, py 585-707 ----
    octo_plate(K, sx, 1.22, 3.04, 0.34, _oct(*PLATE_C, 0.95, 0.95, 0.40, PLATE_TILT), 'red', f'Thigh.{sd}',
               bev=0.06, studs=dict(spacing=0.5, keep=0.45),
               glyph=dict(name='s', dir=(sx, 0, 0), scale=0.46, angle=-PLATE_TILT * sx, width=0.12, flip=fl))
    # ---- thigh (Thigh): hidden dark column from the hip socket down into the knee ----
    K.frustum(X(2.12, -0.70, 3.30), X(LEG_X - 0.10, -0.45, 2.00), 1.05, 1.40, 1.15, 1.30, up=(0, -1, 0),
              mat='red_dk', bone=f'Thigh.{sd}', bev=0, studs=False)
    # ---- knee chunk (Thigh): concept outline (y, z) front-top (-1.67, 2.37) -> low point (-0.94, 1.62)
    #      -> (-0.47, 1.75) -> back (0.20, 2.17); top hidden in the plate ----
    knee = [(-1.58, 2.62), (-1.58, 2.34), (-0.92, 1.64), (-0.40, 1.74), (0.22, 2.12), (0.22, 2.62)]
    # outer face leans in toward the top so it tucks under the plate (no ledge sticking out above)
    taper_prism(K, sx, knee, 1.95, LEG_X + 0.58, 2.98, 'red', f'Thigh.{sd}', bev=0.11,
                studs=dict(spacing=0.5, keep=0.7))
    # ---- shin (Shin): chunky block, 'G' (hook) glyph on the outer face ----
    sz = (1.40, 1.44, 1.30)
    K.box(X(LEG_X, -0.17, 1.55), sz, mat='red', bone=f'Shin.{sd}', bev=0.11, studs=dict(spacing=0.52, keep=0.6),
          glyph=dict(name='hook', dir=(sx, 0, 0), scale=0.37, width=0.11, flip=not fl))
    # front-face 'G' on a narrow inlay toward the outer edge: the part of the hind shin that shows past
    # the front leg in the front view (concept px 715-745)
    K.box(X(LEG_X + 0.44, -0.87, 1.58), (0.54, 0.12, 0.80), mat='red', bone=f'Shin.{sd}', bev=0, studs=False,
          glyph=dict(name='hook', dir=(0, -1, 0), scale=0.27, width=0.10, flip=not fl))
    # back-face '2' glyph on a thin inlay plate sunk into the shin's back face (back view)
    K.box(X(LEG_X, 0.53, 1.52), (0.96, 0.12, 0.92), mat='red', bone=f'Shin.{sd}', bev=0, studs=False,
          glyph=dict(name='s', dir=(0, 1, 0), scale=0.34, width=0.11, flip=not fl))
    # ---- foot (Foot): wide block, chamfered toe-top and heel ----
    foot = [(0.62, 0.0), (-1.32, 0.0), (-1.32, 0.52), (-0.90, 1.04), (0.42, 1.04), (0.62, 0.80)]
    K.prism(X(FOOT_X, 0, 0), None, foot, 1.86, mat='red', bone=f'Foot.{sd}', bev=0.12,
            studs=dict(spacing=0.55, keep=0.55))
    # ---- claws (Foot): three black wedge toes on the ground, middle one longest ----
    #      (built about their root at y -0.95 so the outer two can splay out a little)
    y0 = -0.95
    for dx, tip, spl in ((-0.60, -1.64, -7), (0.0, -1.95, 0), (0.60, -1.64, 7)):
        L = tip - y0
        claw = [(0.0, 0.0), (L, 0.0), (L, 0.40), (L + 0.32, 0.80), (0.0, 0.82)]
        K.prism(X(FOOT_X + dx, y0, 0), mir(bk.rot('Z', spl), sx), claw, 0.54, mat='black', bone=f'Foot.{sd}',
                bev=0, studs=False)   # unbevelled: small dark blocks, saves ~40 tris each for the glyphs


def build(K, G):
    for sx in (1, -1):
        _leg(K, sx)
