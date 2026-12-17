"""Tail: 8 stepped red segment blocks with an orange plate under each, ending in a faceted arrowhead.

Frame: height 10, ground z=0, faces -Y, +X = creature LEFT; the tail is centred on x=0 (every block is
symmetric, nothing to mirror). Bones front to back: Tail1 (S1), Tail2 (S2-S3), Tail3 (S4-S5),
Tail4 (S6-S7), Tail5 (S8 neck + arrowhead).

Measured on the side concept (y = (px - 530.2) / 64.18, z = (849.1 - py) / 64.18):
  red segment seams px 545 | 613 | 645 | 682 | 725 | 763 | 798 | 832 | 870 (arrow base) -> 947 (tip)
  red tops py 613, 637, 637, 652, 660, 664, 670, 673; red/orange seam py 676 -> 700; orange bottom py 722 -> 713
  arrowhead back edge px 870 from py 647 to 743, tip px 947 py 697 (ridge at mid height).
Widths from the guide sections, ~0.05 chunkier (half-width 0.86 at the root -> 0.47 at the neck, arrowhead 0.60).
S1 is a little wider than the torso's tail socket so its studded flank covers the socket from the side; it
carries two orange plates like the concept (the front one plain, running forward under the hips).
Every block reaches OVL forward inside the one before it, so nothing gaps when a Tail bone bends.
The top centre line (x=0) is left clean for back_spikes: the two top studs per segment sit off-centre
(clear strip |x| < 0.34 on S2 narrowing to |x| < 0.14 on S7).
"""


def _bev(size, a):
    return min(0.45, a / min(size))


# visible span (seam to seam) and heights:
# (y_start, y_end, red top, red bottom front, red bottom rear, orange bottom, half width, bone)
SEGS = [
    (0.50, 1.30, 3.70, 2.68, 2.57, 1.97, 0.86, 'Tail1'),
    (1.30, 1.80, 3.31, 2.51, 2.48, 1.98, 0.74, 'Tail2'),
    (1.80, 2.38, 3.28, 2.46, 2.43, 1.99, 0.70, 'Tail2'),
    (2.38, 3.05, 3.07, 2.40, 2.37, 2.01, 0.65, 'Tail3'),
    (3.05, 3.64, 2.95, 2.35, 2.32, 2.04, 0.60, 'Tail3'),
    (3.64, 4.18, 2.88, 2.31, 2.28, 2.07, 0.56, 'Tail4'),
    (4.18, 4.71, 2.79, 2.27, 2.24, 2.10, 0.52, 'Tail4'),
]
OVL = 0.14          # each block reaches this far forward inside the one before it (no gaps when the tail bends)
DROOP, TAPER = 0.02, 0.03
NECK = (4.71, 5.40, 2.74, 2.13, 0.47, 'Tail5')
ARROW_Y0, ARROW_TIP = 5.30, (0.0, 6.50, 2.38)
ARROW_ZT, ARROW_ZB, ARROW_HW = 3.19, 1.62, 0.60
ARROW_BACK = (0.0, 5.02, 2.22)     # back pivot: low and tucked under the neck -> the concept's dark under-wedge


def _seg(K, y0, y1, top0, top1, bot0, bot1, hw0, hw1, mat, bone, a, studs):
    """tapered block between y0 and y1 with explicit top / bottom heights at both ends."""
    p0 = (0.0, y0, (top0 + bot0) / 2)
    p1 = (0.0, y1, (top1 + bot1) / 2)
    h0, h1 = top0 - bot0, top1 - bot1
    w0, w1 = 2 * hw0, 2 * hw1
    return K.frustum(p0, p1, w0, h0, w1, h1, mat=mat, bone=bone, bev=_bev((w0, h0, w1, h1, y1 - y0), a), studs=studs)


def _studs(top_hw, size):
    """stud grid with exactly two studs across the top face (off the spike line) and one per flank."""
    marg = size * 0.62
    return dict(spacing=max(0.3, 2 * (top_hw - marg) - 0.04), keep=1.0, size=size)


def build(K, G):
    for i, (y0, y1, top, rb0, rb1, ob, hw, bone) in enumerate(SEGS):
        a = 0.13
        size = 0.2 if hw > 0.6 else 0.17
        f = y0 - (OVL if i else 0.0)         # hidden front tongue inside the previous segment
        # red segment: level top (tiny droop), slight taper toward the rear
        _seg(K, f, y1, top, top - DROOP, rb0, rb1, hw, hw - TAPER, 'red', bone, a, _studs(hw - TAPER - a, size))
        # orange underside plate: tucked up into the red, a hair narrower so the red reads as the cap;
        # one stud per flank, sized to the plate (the rear plates are thin)
        ot0, ot1 = rb0 + 0.07, rb1 + 0.07
        ab = min(0.09, 0.2 * (ot1 - ob))
        ss = min(0.17, 0.85 * (ot1 - ob - 2 * ab) / (2 * 0.62))
        ost = dict(spacing=1.2, keep=1.0, size=ss, min_area=0.05) if ss >= 0.1 else False
        if i == 0:
            # S1 carries two orange plates like the concept (px 540-573 | 573-608): the front one is plain and
            # runs forward under the hips toward the belly; the rear one's front face is buried in it.
            _seg(K, 0.28, 0.74, ot0 + 0.02, ot0, ob + 0.02, ob + 0.02, hw - 0.05, hw - 0.05, 'orange', bone, ab, False)
            f = 0.62
        _seg(K, f + 0.03, y1 - 0.02, ot0, ot1, ob, ob, hw - 0.03, hw - 0.06, 'orange', bone, ab, ost)
    # neck: red block tapering into the arrowhead, a small orange plate under its front half
    y0, y1, top, ob, hw, bone = NECK
    _seg(K, y0 - OVL, y1, top, top - 0.08, 2.28, 2.32, hw, hw - 0.08, 'red', bone, 0.11,
         dict(spacing=0.43, keep=1.0, size=0.15))   # one pair on top, one stud per flank
    _seg(K, y0 - OVL + 0.03, 5.06, 2.38, 2.38, ob, ob + 0.03, hw - 0.04, hw - 0.07, 'orange', bone, 0.07,
         dict(spacing=1.2, keep=1.0, size=0.13))
    # arrowhead: diamond section (tall, a bit narrower than tall) with a sharp tip and a low back pivot
    yb = ARROW_Y0
    zc = (ARROW_ZT + ARROW_ZB) / 2
    outline = [(0.0, yb, ARROW_ZT), (ARROW_HW, yb, zc), (0.0, yb, ARROW_ZB), (-ARROW_HW, yb, zc)]
    K.bipyramid(outline, ARROW_TIP, ARROW_BACK, mat='red', bone='Tail5')
