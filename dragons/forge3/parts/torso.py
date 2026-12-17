"""Torso: the boxy body core the other parts plug into.

Frame: height 10, ground z=0, faces -Y, +X = creature LEFT. Built as centre cores + a LEFT-side plate set
mirrored to the right (x -> -x; the torso bones are central so only geometry mirrors).

Bones: chest core + shoulder yoke -> Chest, mid barrel -> Spine, pelvis + tail socket -> Hips.
Side view targets (concept px): barrel top py ~560 (z 4.55), side seam py ~615 (z 3.65), red bottom py ~670
(z 2.8, orange belly below), Spine/Hips seam px ~402 (y -2.0), pelvis rear px ~550 (y 0.3).
"""


def _bev(size, a):
    """absolute bevel a -> kit fraction of the smallest size."""
    return min(0.45, a / min(size))


def B(K, c, s, a=0.14, **kw):
    return K.box(tuple(c), tuple(s), bev=_bev(s, a), **kw)


def F(K, p0, p1, w0, h0, w1, h1, a=0.14, **kw):
    L = sum((p1[i] - p0[i]) ** 2 for i in range(3)) ** 0.5
    return K.frustum(tuple(p0), tuple(p1), w0, h0, w1, h1, bev=_bev((w0, h0, w1, h1, L), a), **kw)


def _side(K, sx):
    """one side's plates; sx = +1 (left) or -1 (right)."""
    def X(x, y, z):
        return (x * sx, y, z)
    # shoulder yoke half: solid top where the wing arm roots (joints.wing_root_L ~ (1.3, -3.97, 6.2))
    # side profile (y, z): flat top under the wing root, chamfered rear sloping down to the mid back
    K.prism(X(0.73, 0, 0), None, [(-4.78, 4.66), (-3.06, 4.66), (-3.06, 5.30), (-3.60, 5.98), (-4.78, 5.98)],
            1.50, mat='red', bone='Chest', bev=0.16, studs=True)
    # mid back: upper plate (overhangs) + lower flank, two columns like the concept's side gap
    B(K, X(0.62, -2.68, 4.08), (1.30, 1.30, 0.98), 0.14, mat='red', bone='Spine', studs=True)
    B(K, X(0.90, -2.66, 3.24), (0.44, 1.36, 0.96), 0.12, mat='red', bone='Spine', studs=True)
    # pelvis: top plate one shingle lower, flank, broad side faces for the thigh plates
    B(K, X(0.66, -1.48, 3.96), (1.36, 1.22, 0.86), 0.14, mat='red', bone='Hips', studs=True)
    B(K, X(0.64, -0.36, 3.82), (1.30, 1.22, 0.80), 0.14, mat='red', bone='Hips', studs=True)
    B(K, X(1.02, -0.90, 3.17), (0.50, 2.30, 0.86), 0.12, mat='red', bone='Hips', studs=True)
    # leg sockets: hidden solid plugs reaching out toward the shoulder / thigh armour (dark, no studs)
    B(K, X(1.38, -4.20, 4.20), (0.80, 1.60, 1.20), 0.12, mat='red_dk', bone='Chest', studs=False)
    B(K, X(1.55, -1.10, 3.45), (0.70, 1.60, 0.95), 0.12, mat='red_dk', bone='Hips', studs=False)


def build(K, G):
    # ---- centre cores (hidden backbone, dark so seams read deep) ----
    # chest core: deep block behind the orange chest plates, narrows a little to the front
    F(K, (0, -3.05, 3.98), (0, -5.25, 4.10), 2.50, 2.64, 2.20, 2.40, 0.18, mat='red_dk', bone='Chest', studs=False)
    # mid barrel core
    B(K, (0, -2.60, 3.62), (2.00, 1.90, 1.80), 0.18, mat='red_dk', bone='Spine', studs=False)
    # pelvis core
    B(K, (0, -0.85, 3.45), (2.20, 2.40, 1.62), 0.18, mat='red_dk', bone='Hips', studs=False)
    # tail socket: rear face for Tail1 to plug into
    F(K, (0, 0.20, 3.30), (0, 0.95, 3.15), 1.90, 1.50, 1.60, 1.24, 0.12, mat='red', bone='Hips', studs=False)
    for sx in (1, -1):
        _side(K, sx)
