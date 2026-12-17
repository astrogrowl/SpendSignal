"""Fire dragon, built from block plates with the BlockForge kit.

Run: /root/bvenv/bin/python build.py [hero|side|front|all|none] [preview] [turn]
Units: 1 = 100 px of ref/side.png (about 1 Roblox stud). The dragon faces -Y, its left side is +X, Z is up.
"""
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kit'))
import bpy
from mathutils import Vector as V, Matrix as M
import blockkit as bk
from blockkit import rot

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True)

PAL = {
    'red':       dict(color='#c8141a', rough=0.5),
    'red_hi':    dict(color='#d82420', rough=0.45),
    'orange':    dict(color='#ff9a0e', rough=0.5),
    'orange_hi': dict(color='#ffb61f', rough=0.45),
    'memb':      dict(color='#ff8d0b', rough=0.55),
    'memb_stud': dict(color='#ffbf22', rough=0.5),
    'black':     dict(color='#29262a', rough=0.55),
    'black_hi':  dict(color='#3d383f', rough=0.5),
    'tooth':     dict(color='#ffc935', rough=0.4),
    'mouth':     dict(color='#4a0909', rough=0.7),
    'glow':      dict(color='#ffd21a', emit=2.4),
    'glow_rim':  dict(color='#ff6a00', emit=1.2),
    'eye':       dict(color='#ffe03a', emit=4.0),
}

BONES = ['HumanoidRootPart', 'Hips', 'Spine', 'Chest', 'Neck1', 'Neck2', 'Head', 'Jaw',
         'Tail1', 'Tail2', 'Tail3', 'Tail4', 'Tail5']
for _s in 'LR':
    BONES += [f'UpperArm.{_s}', f'LowerArm.{_s}', f'Hand.{_s}', f'Thigh.{_s}', f'Shin.{_s}', f'Foot.{_s}',
              f'Wing1.{_s}', f'Wing2.{_s}', f'WingHand.{_s}']

X = V((1, 0, 0))
JOINTS = {}          # named points the rig uses

# spine chain from under the head to the tail tip:
# (Y, Z, width, height, bone of the segment that starts here, region, spike height)
CHAIN = [
    (-4.95, 7.05, 1.80, 1.75, 'Neck2', 'neck', 0.8),
    (-5.30, 6.05, 2.00, 1.90, 'Neck2', 'neck', 0.9),
    (-5.15, 5.05, 2.25, 2.05, 'Neck1', 'neck', 1.0),
    (-4.72, 4.10, 2.50, 2.20, 'Neck1', 'chest', 1.1),
    (-4.30, 3.30, 2.80, 2.40, 'Chest', 'body', 1.25),
    (-3.10, 3.05, 2.90, 2.35, 'Chest', 'body', 1.35),
    (-1.90, 2.95, 2.70, 2.15, 'Spine', 'body', 1.35),
    (-0.75, 2.85, 2.60, 2.05, 'Spine', 'body', 1.3),
    (0.40, 2.78, 2.50, 1.95, 'Hips', 'body', 1.25),
    (1.50, 2.68, 2.30, 2.10, 'Tail1', 'tail', 1.15),
    (2.60, 2.53, 1.90, 1.75, 'Tail2', 'tail', 1.0),
    (3.70, 2.40, 1.50, 1.40, 'Tail3', 'tail', 0.85),
    (4.70, 2.29, 1.15, 1.10, 'Tail4', 'tail', 0.7),
    (5.62, 2.21, 0.85, 0.82, 'Tail5', 'tail', 0.0),
    (6.05, 2.18, 0.72, 0.70, 'Tail5', 'tail', 0.0),
]

STUD = dict(spacing=0.5, keep=0.8, size=0.26, height=0.1)


def st(**kw):
    d = dict(STUD); d.update(kw); return d


def octagon(L, H, c):
    return [(-L/2 + c, -H/2), (L/2 - c, -H/2), (L/2, -H/2 + c), (L/2, H/2 - c),
            (L/2 - c, H/2), (-L/2 + c, H/2), (-L/2, H/2 - c), (-L/2, -H/2 + c)]


def shield(w, L, v):
    """Chevron plate outline in (lateral, tangent): straight front edge, V-shaped back edge."""
    return [(-w/2, -L/2), (w/2, -L/2), (w/2, L/2 - v), (0, L/2 + v*0.35), (-w/2, L/2 - v)]


def build():
    k = bk.Kit(PAL, BONES, seed=11)
    k.stud_mat = {'red': 'red_hi', 'orange': 'orange_hi', 'black': 'black_hi'}
    P = [V((0, c[0], c[1])) for c in CHAIN]
    JOINTS['chain'] = P

    # ---------- neck, torso, tail ----------
    for i in range(len(CHAIN) - 1):
        y0, z0, w0, h0, bone, reg, hs = CHAIN[i]; y1, z1, w1, h1, *_ = CHAIN[i + 1]
        a, b = P[i], P[i + 1]; t = (b - a).normalized(); d = X.cross(t)
        R = M((X, t, d)).transposed()
        L = (b - a).length; ext = 0.24
        k.frustum(a - t*ext, b + t*ext*0.6, w0, h0, w1, h1, up=d, mat='red', bone=bone, bev=0.2, studs=st(keep=0.7))
        for s in (1, -1):
            for zf, us in ((0.2, (0.28, 0.76)), (-0.24, (0.5,))):
                for u in us:
                    p = a.lerp(b, u); wl = w0 + (w1 - w0)*u; hl = h0 + (h1 - h0)*u
                    low = zf < 0
                    if hl < 0.9 and low and reg == 'neck': continue
                    m = 'orange' if (low and reg in ('body', 'tail')) else 'red'
                    ln = L*(0.5 if len(us) == 2 else 0.92)
                    k.box(p + X*s*(wl/2 + 0.07) + d*zf*hl, (0.28, ln, hl*(0.36 if low else 0.4)), R, mat=m, bone=bone,
                          bev=0.28, studs=st(mat=m))
            if h0 > 0.8:   # top plates either side of the spikes
                k.box(a.lerp(b, 0.5) + d*(h0/2 + 0.05) + X*s*(w0*0.28), (w0*0.36, L*0.85, 0.26), R, mat='red',
                      bone=bone, bev=0.3, studs=st())
        # chevron belly plates on the ventral side (the chest has its own column)
        if reg != 'chest':
            nb = 2 if reg == 'neck' else (3 if L > 0.9 else 2)
            for jb in range(nb):
                u = (jb + 0.5)/nb
                p = a.lerp(b, u); wl = w0 + (w1 - w0)*u; hl = h0 + (h1 - h0)*u
                Rb = M((d, X, t)).transposed()      # local x = dorsal (extrude), y = lateral, z = tangent
                lw = 0.96 if reg == 'neck' else 0.9
                k.prism(p - d*(hl/2 - 0.06), Rb, shield(wl*lw, L/nb*1.32, wl*0.1), 0.2, mat='orange', bone=bone,
                        bev=0.06, studs=st(mat='orange', keep=0.7))
        # one big dorsal blade per segment
        if hs > 0:
            p = a.lerp(b, 0.5); hl = (h0 + h1)/2
            base = p + d*(hl/2 + 0.18)
            k.spike(base, base + d*hs + t*hs*0.5, 0.5, min(1.25, L*0.95), up=t, mat='red', bone=bone)

    # chest: one big block and a column of chevron plates down its front
    k.box((0, -4.6, 3.6), (2.8, 2.05, 2.7), mat='red', bone='Chest', bev=0.22, studs=st(keep=0.7))
    Rc = M((V((0, 1, 0)), X, V((0, 0, -1)))).transposed()
    for j, (z, w) in enumerate(((5.0, 1.95), (4.32, 1.9), (3.64, 1.78), (2.98, 1.6), (2.4, 1.35))):
        k.prism((0, -5.66 + 0.04*j, z), Rc, shield(w, 0.82, 0.2), 0.26, mat='orange', bone='Chest', bev=0.07,
                studs=st(mat='orange', keep=0.75))

    # neck lightning glyphs
    for s in (1, -1):
        a, b = P[1], P[2]; t = (b - a).normalized(); d = X.cross(t)
        c = a.lerp(b, 0.5) + X*s*(2.12/2 + 0.2) + d*0.1
        k.box(c, (0.06, 0.95, 1.1), M((X, t, d)).transposed(), mat='red', bone='Neck2', bev=0, studs=False,
              glyph=dict(name='bolt', dir=X*s, scale=0.5, width=0.16))

    # tail arrowhead (1.5x)
    ty, tz, sc = 8.3, 2.17, 1.5
    pts = [(0, 0), (-0.9, 0.6), (-1.4, 0.8), (-1.15, 0.2), (-1.65, 0.14), (-1.65, -0.14), (-1.15, -0.2), (-1.4, -0.8),
           (-0.9, -0.6)]
    out = [(0, ty + dy*sc, tz + dz*sc) for dy, dz in pts]
    k.bipyramid(out, (0.36, ty - 0.9*sc, tz), (-0.36, ty - 0.9*sc, tz), mat='red', bone='Tail5')
    JOINTS['tail_tip'] = V((0, ty, tz))

    head(k)

    # ---------- legs ----------
    for s, sl in ((1, 'L'), (-1, 'R')):
        k.prism((s*1.7, -3.35, 3.7), None, octagon(2.3, 2.1, 0.62), 0.78, mat='red', bone='Chest', bev=0.14,
                studs=st(), glyph=dict(name='greek', dir=X*s, scale=0.68, flip=s < 0, width=0.2))
        k.box((s*1.72, -3.5, 2.05), (1.7, 1.65, 1.6), mat='red', bone=f'UpperArm.{sl}', bev=0.2, studs=st())
        k.box((s*1.75, -3.7, 1.05), (1.6, 1.55, 1.0), mat='red', bone=f'LowerArm.{sl}', bev=0.2, studs=st(),
              glyph=dict(name='meander', dir=X*s, scale=0.4, width=0.15, flip=s < 0))
        foot(k, V((s*1.78, -3.95, 0.42)), f'Hand.{sl}')
        k.prism((s*1.62, -0.05, 2.75), None, octagon(2.1, 2.0, 0.55), 0.76, mat='red', bone='Hips', bev=0.14,
                studs=st(), glyph=dict(name='greek', dir=X*s, scale=0.62, flip=s > 0, width=0.19))
        k.box((s*2.3, 0.15, 1.85), (1.9, 1.9, 1.5), mat='red', bone=f'Thigh.{sl}', bev=0.2, studs=st())
        k.box((s*2.85, 0.35, 0.98), (1.75, 1.7, 1.0), mat='red', bone=f'Shin.{sl}', bev=0.2, studs=st(),
              glyph=dict(name='meander', dir=X*s, scale=0.4, width=0.15, flip=s > 0))
        foot(k, V((s*2.95, 0.12, 0.42)), f'Foot.{sl}')
        JOINTS[f'front.{sl}'] = (V((s*1.6, -3.45, 2.95)), V((s*1.72, -3.6, 1.55)), V((s*1.76, -3.8, 0.8)), V((s*1.78, -5.2, 0.4)))
        JOINTS[f'hind.{sl}'] = (V((s*1.9, 0.1, 2.65)), V((s*2.7, 0.3, 1.45)), V((s*2.92, 0.3, 0.8)), V((s*2.95, -1.1, 0.4)))

    for s, sl in ((1, 'L'), (-1, 'R')):
        wing(k, s, sl)

    n = k.resolve_studs()
    print('studs', n)
    return k


# head space: written around HC, scaled by HSC, lifted by HOFF
HC = V((0, -5.6, 6.4)); HSC = 1.12; HOFF = V((0, -0.35, 1.25))


def hpt(x, y, z): return HC + HOFF + (V((x, y, z)) - HC)*HSC


def head(k):
    h = hpt
    def hs(v): return v*HSC
    H, J = 'Head', 'Jaw'
    k.box(h(0, -5.2, 6.75), hs(V((1.75, 1.6, 1.45))), mat='red', bone=H, bev=0.22, studs=st(size=0.22))
    k.frustum(h(0, -5.55, 6.62), h(0, -7.15, 6.52), 1.38*HSC, 0.94*HSC, 1.02*HSC, 0.66*HSC, up=(0, 0, 1), mat='red',
              bone=H, bev=0.18, studs=st(size=0.22, keep=0.6), shear=(0, 0.1))
    k.box(h(0, -6.35, 7.05), hs(V((0.78, 1.3, 0.3))), mat='red', bone=H, bev=0.3, studs=st(size=0.22))
    for (y0, z0), (y1, z1), w in (((-5.75, 7.35), (-5.25, 8.0), 0.45), ((-5.3, 7.45), (-4.7, 8.25), 0.5),
                                  ((-4.85, 7.4), (-4.15, 8.1), 0.48)):
        k.spike(h(0, y0, z0), h(0, y1, z1), w, 0.75, mat='red', bone=H)                  # crest
    for s in (1, -1):
        k.box(h(s*0.26, -7.13, 6.82), hs(V((0.2, 0.12, 0.13))), mat='mouth', bone=H, bev=0, studs=False)
        Rb = rot('Z', s*12) @ rot('X', -20) @ rot('Y', s*16)
        k.box(h(s*0.53, -5.8, 7.4), hs(V((0.7, 1.05, 0.36))), Rb, mat='red', bone=H, bev=0.25, studs=False)
        k.box(h(s*0.86, -5.85, 7.05), hs(V((0.16, 0.6, 0.28))), rot('X', -14), mat='eye', bone=H, bev=0.2, studs=False,
              solid=False)
        k.box(h(s*0.84, -4.95, 6.3), hs(V((0.42, 1.0, 0.95))), mat='red', bone=H, bev=0.25, studs=st(size=0.22))
        # frill: a ring of chunky cones behind the head
        for ang, ln, w in ((80, 0.85, 0.5), (50, 1.1, 0.58), (20, 1.25, 0.6), (-10, 1.25, 0.6), (-40, 1.1, 0.56),
                           (-70, 0.85, 0.5)):
            ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            base = V((s*ca*0.72, -4.75, 6.6 + sa*0.68))
            ap = base + V((s*ca*ln, 0.8, sa*ln*0.9))
            k.spike(h(*base), h(*ap), w, w*1.25, mat='red', bone=H)
        k.spike(h(s*0.75, -5.45, 5.95), h(s*1.45, -4.85, 5.35), 0.42, 0.52, mat='red', bone=J)
        # horns: black, chunky, curving up, out and back
        hp = [h(s*0.52, -4.95, 7.4), h(s*0.8, -4.7, 7.98), h(s*1.1, -4.38, 8.38), h(s*1.36, -4.0, 8.6),
              h(s*1.5, -3.58, 8.66)]
        ws = [0.98, 0.82, 0.66, 0.5]
        for j in range(4):
            a, b = hp[j], hp[j + 1]; t = (b - a).normalized()
            k.frustum(a - t*0.12, b + t*0.06, ws[j], ws[j]*1.05, ws[j]*0.86, ws[j]*0.9, up=V((s*0.3, 1, 0.2)),
                      mat='black', bone=H, bev=0.18, studs=st(size=0.17, spacing=0.36, keep=0.7, mat='black'))
        tdir = (hp[4] - hp[3]).normalized()
        k.spike(hp[4] - tdir*0.08, hp[4] + tdir*0.85, 0.44, 0.46, mat='black', bone=H)
    k.box(h(0, -5.95, 6.05), hs(V((1.05, 1.75, 0.6))), rot('X', -14), mat='mouth', bone=J, bev=0.1, studs=False,
          solid=False)
    k.frustum(h(0, -4.95, 5.95), h(0, -6.78, 5.32), 1.3*HSC, 0.54*HSC, 0.94*HSC, 0.44*HSC, up=(0, 0.3, 1), mat='red',
              bone=J, bev=0.2, studs=st(size=0.22, keep=0.6))
    for s in (1, -1):
        for y in (-6.95, -6.55, -6.15, -5.75):
            zb = 6.2 + (y + 7.0)*0.02
            k.spike(h(s*0.43, y, zb + 0.05), h(s*0.43, y - 0.04, zb - 0.45), 0.2, 0.24, mat='tooth', bone=H)
        for y in (-6.45, -6.0, -5.6):
            zj = 5.35 + (y + 6.78)*(-0.34)
            k.spike(h(s*0.38, y, zj + 0.12), h(s*0.38, y + 0.03, zj + 0.52), 0.19, 0.22, mat='tooth', bone=J)
        k.spike(h(s*0.2, -7.08, 6.24), h(s*0.2, -7.12, 5.72), 0.21, 0.24, mat='tooth', bone=H)
        k.spike(h(s*0.2, -6.64, 5.55), h(s*0.2, -6.66, 6.04), 0.19, 0.22, mat='tooth', bone=J)
    JOINTS['head'] = (hpt(0, -4.85, 6.55), hpt(0, -7.1, 6.6))
    JOINTS['jaw'] = (hpt(0, -4.95, 5.95), hpt(0, -6.78, 5.32))


def foot(k, c, bone):
    k.box(c, (1.85, 1.9, 0.84), mat='red', bone=bone, bev=0.2, studs=st())
    for dx in (-0.6, 0.0, 0.6):
        p0 = V((c.x + dx, c.y - 0.55, 0.47)); p1 = V((c.x + dx, c.y - 1.35, 0.4))
        k.frustum(p0, p1, 0.56, 0.95, 0.5, 0.74, mat='black', bone=bone, bev=0.18, studs=False, shear=(0, -0.1))
        k.spike(p1 + V((0, 0.15, 0.03)), p1 + V((0, -0.22, -0.3)), 0.46, 0.62, up=(0, 0, 1), mat='black', bone=bone)


def wing_points(s):
    """Wing joints in the wing plane (x outward, z up), with a slight backward sweep toward the tips."""
    def wp(x, z): return V((s*x, -2.85 + 0.16*(x - 1.2) + 0.12*(8.6 - z), z))
    pts = dict(S=wp(1.15, 4.6), E=wp(2.0, 6.6), W=wp(3.2, 8.3), K1=wp(6.3, 8.8), T0=wp(9.4, 6.6),
               T1=wp(7.8, 5.05), T2=wp(5.6, 3.75), T3=wp(3.35, 3.65), B=wp(1.4, 3.95))
    pts['S'].y = -3.0; pts['B'].y = -2.4
    return pts


def wing(k, s, sl):
    p = wing_points(s); S, E, W, K1, T0, T1, T2, T3, B = (p[n] for n in ('S', 'E', 'W', 'K1', 'T0', 'T1', 'T2', 'T3', 'B'))
    n = (K1 - W).cross(T2 - W).normalized()
    if n.y > 0: n = -n
    b1, b2, bh = f'Wing1.{sl}', f'Wing2.{sl}', f'WingHand.{sl}'
    JOINTS[f'wing.{sl}'] = (S, E, W, K1)

    def arc(a, b, sag=0.42, m=5):
        mid = (a + b)/2; pull = (W - mid)
        return [a.lerp(b, i/m) + pull*sag*math.sin(math.pi*i/m)/(1 + 0.6*(pull.length > 4)) for i in range(1, m)]

    ms = dict(panel=True, spacing=0.62, keep=0.8, size=0.24, height=0.05, mat='memb_stud')
    for poly, rb in (([W, K1, T0] + arc(T0, T1) + [T1], -0.35), ([W, T1] + arc(T1, T2) + [T2], -0.32),
                     ([W, T2] + arc(T2, T3) + [T3], -0.3)):
        k.poly(poly, 0.08, mat='memb', bone=bh, studs=ms, pivot='raised', raise_by=rb*s)
    k.poly([S, E, W, T3] + arc(T3, B, 0.3, 3) + [B], 0.08, mat='memb', bone=b2, studs=ms, pivot='raised',
           raise_by=-0.25*s)
    bst = st(spacing=0.52, keep=0.95, size=0.24)
    for a, b, w0, w1, bone in [(S, E, 1.0, 0.92, b1), (E, W, 0.92, 0.84, b2), (W, K1, 0.8, 0.7, bh),
                               (K1, T0, 0.7, 0.55, bh), (W, T1, 0.66, 0.5, bh), (W, T2, 0.62, 0.46, bh),
                               (W, T3, 0.56, 0.42, bh)]:
        t = (b - a).normalized()
        k.frustum(a - t*0.2, b + t*0.1, w0, 0.6, w1, 0.5, up=n, mat='red', bone=bone, bev=0.2, studs=bst)
    for tp, frm in ((T0, K1), (T1, W), (T2, W), (T3, W)):
        t = (tp - frm).normalized(); k.spike(tp - t*0.06, tp + t*0.55, 0.46, 0.5, up=n, mat='red', bone=bh)
    t = (E - S).normalized()
    k.box(S.lerp(E, 0.55) + n*0.3, (0.95, 1.25, 0.14), M((t.cross(n), t, n)).transposed(), mat='red', bone=b1, bev=0.3,
          studs=False, glyph=dict(name='meander', dir=n, scale=0.36, width=0.14))
    t = (W - E).normalized()
    k.box(W, (1.25, 1.25, 0.9), M((t.cross(n), t, n)).transposed(), mat='red', bone=b2, bev=0.22,
          studs=st(size=0.22), glyph=dict(name='greek', dir=n, scale=0.42, width=0.14))
    c0 = W + n*0.05; c1 = W + V((s*0.2, -0.4, 0.7)); c2 = W + V((s*0.4, -0.75, 1.35)); c3 = W + V((s*0.5, -1.45, 1.65))
    k.frustum(c0, c1, 0.66, 0.66, 0.54, 0.54, up=(0, -1, 0), mat='black', bone=b2, bev=0.18, studs=False)
    k.frustum(c1 - (c1 - c0).normalized()*0.08, c2, 0.54, 0.54, 0.4, 0.4, up=(0, -1, 0), mat='black', bone=b2, bev=0.18,
              studs=False)
    k.spike(c2 - (c2 - c1).normalized()*0.08, c3, 0.38, 0.38, mat='black', bone=b2)


def scene(k):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = bk.make_materials(PAL)
    ob = k.to_object('FireDragon', mats)
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    print('triangles', tris, 'verts', len(ob.data.vertices))
    return ob


def clear_stage():
    for o in list(bpy.data.objects):
        if o.name.startswith(('Cam', 'Sun', 'Baseplate', 'Cloud')): bpy.data.objects.remove(o)


VIEWS = {  # name: (camera location, target, ortho scale, sun direction)
    'side': ((30, 0, 4.4), (0, 0, 4.4), 15.36, (1, -0.3, 0.8)),
    'front': ((0, -30, 4.54), (0, 0, 4.54), 14.75, (-0.3, -1, 0.8)),
}
HERO_CAM = ((-18.0, -13.0, 3.4), (0.4, -1.0, 5.1), 34)


def hero(path, res, samples):
    clear_stage()
    loc, tgt, lens = HERO_CAM
    bk.stage(ground=True, sun_dir=(-0.85, -0.3, 0.8), clouds_toward=V(tgt) - V(loc))
    bk.camera(loc, tgt, lens=lens)
    bk.setup_render(res=res, samples=samples)
    bk.render(path)


def turntable(path, n=6, res=(560, 380)):
    """Contact sheet of the model from n angles around it (for checking the 3-D shape)."""
    from PIL import Image
    tiles = []
    for i in range(n):
        clear_stage()
        a = math.radians(-120 + i*360/n)
        loc = (24*math.cos(a), -1.0 + 24*math.sin(a), 7.5)
        bk.stage(ground=True, sun_dir=(loc[0], loc[1], 12))
        bk.camera(loc, (0, -1.0, 4.5), lens=30)
        bk.setup_render(res=res, samples=12, bloom=False)
        f = os.path.join(OUT, f'_turn{i}.png'); bk.render(f); tiles.append(Image.open(f).convert('RGB'))
    cols = 3; rows = (n + cols - 1)//cols
    sheet = Image.new('RGB', (res[0]*cols, res[1]*rows), 'white')
    for i, t in enumerate(tiles): sheet.paste(t, ((i % cols)*res[0], (i//cols)*res[1]))
    sheet.save(path)
    for i in range(n): os.remove(os.path.join(OUT, f'_turn{i}.png'))


if __name__ == '__main__':
    args = sys.argv[1:]
    what = args[0] if args else 'hero'
    prev = 'preview' in args
    res = (768, 512) if prev else (1536, 1024)
    k = build()
    ob = scene(k)
    if what in ('hero', 'all'):
        hero(os.path.join(OUT, 'hero.png'), res, 24 if prev else 64)
    for v in ('side', 'front'):
        if what in (v, 'all'):
            clear_stage(); loc, tgt, osc, sd = VIEWS[v]
            bk.stage(ground=False, sun_dir=sd)
            bk.camera(loc, tgt, ortho=osc, name='Cam' + v)
            bk.setup_render(res=res, samples=16 if prev else 32, bloom=False, transparent=True)
            bk.render(os.path.join(OUT, f'{v}_raw.png'))
    if 'turn' in args:
        turntable(os.path.join(OUT, 'turn.png'))
    if what != 'none': bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, '_model_only.blend'))
