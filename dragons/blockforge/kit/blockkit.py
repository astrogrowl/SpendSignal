"""BlockForge kit: builds chunky block-plate creatures in Blender (bpy).

Every piece is real geometry: bevelled plates, raised cube studs, glowing
inlays, spikes, membranes. Each piece follows exactly one bone (rigid skin),
so a rigged model never tears or smears.
"""
import bpy, bmesh, math, random
from mathutils import Vector as V, Matrix as M

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(((x+0.055)/1.055)**2.4 if x > 0.04045 else x/12.92 for x in c) + (1.0,)

def frame_from(t, up):
    """Columns: lateral, tangent, dorsal (right-handed)."""
    t = V(t).normalized(); up = V(up)
    d = (up - t*up.dot(t))
    if d.length < 1e-6: d = V((0, 0, 1)) - t*t.z
    d.normalize(); lat = t.cross(d)
    return M((lat, t, d)).transposed()

def rot(axis, deg):
    return M.Rotation(math.radians(deg), 3, axis)

GLYPHS = {
    'greek':   [[(-0.85, -0.85), (0.85, -0.85), (0.85, 0.85), (-0.5, 0.85), (-0.5, -0.22), (0.38, -0.22), (0.38, 0.35)]],
    'meander': [[(-0.85, 0.85), (-0.85, -0.85), (0.85, -0.85), (0.85, 0.3), (-0.22, 0.3), (-0.22, -0.3), (0.32, -0.3)]],
    'swirl':  [[(-0.9, 0.15), (-0.9, 0.6), (-0.6, 0.9), (0.6, 0.9), (0.9, 0.6), (0.9, -0.55), (0.55, -0.9), (-0.25, -0.9),
                (-0.5, -0.65), (-0.5, -0.05), (-0.2, 0.25), (0.25, 0.25), (0.45, 0.05), (0.45, -0.35)]],
    'wave':   [[(-0.95, 0.35), (-0.95, -0.45), (-0.6, -0.8), (-0.25, -0.45), (-0.25, 0.4), (0.1, 0.75), (0.45, 0.4),
                (0.45, -0.3), (0.75, -0.6), (0.95, -0.4)]],
    'claw':   [[(-0.8, -0.9), (-0.8, 0.2), (-0.35, 0.65), (0.2, 0.65), (0.55, 0.3), (0.55, -0.15), (0.2, -0.45),
                (-0.15, -0.15)], [(0.25, 0.65), (0.8, 0.95)]],
    'flame':  [[(-0.55, -0.95), (-0.55, 0.0), (-0.15, 0.4), (-0.15, 0.95)], [(0.3, -0.95), (0.3, -0.35), (0.7, 0.05),
                (0.7, 0.55)]],
    'spiral': [[(-0.75, 0.75), (0.75, 0.75), (0.75, -0.75), (-0.75, -0.75), (-0.75, 0.25), (0.3, 0.25), (0.3, -0.3), (-0.25, -0.3)]],
    's':      [[(0.75, 0.75), (-0.7, 0.75), (-0.7, 0.0), (0.7, 0.0), (0.7, -0.75), (-0.75, -0.75)]],
    'hook':   [[(-0.75, 0.75), (0.75, 0.75), (0.75, -0.75), (-0.2, -0.75), (-0.2, 0.05), (0.25, 0.05)]],
    'key':    [[(-0.75, -0.75), (-0.75, 0.75), (0.75, 0.75), (0.75, -0.2), (0.0, -0.2), (0.0, 0.25)], [(0.25, -0.75), (0.75, -0.75)]],
    'bolt':   [[(0.25, 1.0), (-0.3, 0.2), (0.25, 0.05), (-0.25, -1.0)]],
    'crack':  [[(-1.0, 0.1), (-0.35, -0.1), (0.1, 0.35), (0.6, 0.1), (1.0, 0.4)], [(0.1, 0.35), (0.0, 1.0)], [(-0.35, -0.1), (-0.5, -0.9)]],
}

class Kit:
    def __init__(self, palette, bones, seed=7):
        self.pal = palette                 # name -> dict(color=hex, emit=float, rough=float)
        self.mats = list(palette.keys())
        self.bones = bones                 # list of bone names
        self.Vs, self.Fs, self.FM, self.FB, self.FP = [], [], [], [], []
        self.solids = []                   # (part_id, planes[(n,d)], aabb_min, aabb_max)
        self.stud_jobs = []                # candidate stud faces
        self.point_jobs = []               # studs at given points (membranes)
        self.rng = random.Random(seed)
        self.part = 0
        self.groups = {}                   # tag -> list of part ids
        self.stud_mat = {}                 # host material -> stud material
        self.stud_taper = 0.72             # top of a stud relative to its base

    # ---------- low level ----------
    def _commit(self, bm, mat, bone, solid=True, tag=None):
        self.part += 1; pid = self.part
        bm.verts.index_update(); off = len(self.Vs)
        self.Vs += [v.co.copy() for v in bm.verts]
        mi = self.mats.index(mat); bi = self.bones.index(bone)
        for f in bm.faces:
            self.Fs.append([v.index + off for v in f.verts]); self.FM.append(mi); self.FB.append(bi); self.FP.append(pid)
        if solid:
            pl = [(f.normal.copy(), f.normal.dot(f.calc_center_median())) for f in bm.faces]
            co = [v.co for v in bm.verts]
            mn = V((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
            mx = V((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
            self.solids.append((pid, pl, mn, mx))
        if tag: self.groups.setdefault(tag, []).append(pid)
        return pid

    def inside(self, p, skip=None, margin=0.0):
        for pid, pl, mn, mx in self.solids:
            if pid == skip: continue
            if p.x < mn.x-margin or p.y < mn.y-margin or p.z < mn.z-margin or p.x > mx.x+margin or p.y > mx.y+margin or p.z > mx.z+margin: continue
            if all(n.dot(p) - d < margin for n, d in pl): return pid
        return None

    def _studs_from(self, bm, pid, mat, bone, spacing, keep, size, min_area, glyph_zone=None, skip_down=True, height=0.07):
        for f in bm.faces:
            if f.calc_area() < min_area: continue
            n = f.normal.copy()
            if skip_down and n.z < -0.55: continue
            self.stud_jobs.append(dict(pts=[v.co.copy() for v in f.verts], n=n, pid=pid, mat=mat, bone=bone,
                                       spacing=spacing, keep=keep, size=size, zone=glyph_zone, h=height))

    def _place(self, bm, mat, bone, solid, studs, tag, glyph=None):
        pid = self._commit(bm, mat, bone, solid, tag)
        zone = None
        if glyph: zone = self._glyph_on(bm, pid, bone, **glyph)
        if studs:
            st = dict(spacing=0.42, keep=0.6, size=0.15, min_area=0.12, mat=mat); st.update(studs if isinstance(studs, dict) else {})
            self._studs_from(bm, pid, st.pop('mat'), bone, glyph_zone=zone, **st)
        bm.free(); return pid

    # ---------- primitives ----------
    def box(self, c, size, R=None, mat='red', bone='Hips', bev=0.15, studs=True, solid=True, tag=None, glyph=None):
        """size: full extents (lateral, tangent, dorsal). bev < 1 means a fraction of the smallest size."""
        R = R or M.Identity(3)
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=V(size), verts=bm.verts)
        b = bev*min(size) if bev < 1 else bev
        if b > 0: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, segments=1, affect='EDGES', profile=0.5, clamp_overlap=True)
        bmesh.ops.transform(bm, matrix=M.Translation(V(c)) @ R.to_4x4(), verts=bm.verts)
        bm.normal_update()
        return self._place(bm, mat, bone, solid, studs, tag, glyph)

    def frustum(self, p0, p1, w0, h0, w1, h1, up=(0, 0, 1), mat='red', bone='Hips', bev=0.15, studs=True, solid=True,
                tag=None, glyph=None, shear=(0, 0)):
        """Tapered block from p0 to p1. w = lateral size, h = dorsal size. shear moves the far end (lateral, dorsal)."""
        p0, p1 = V(p0), V(p1); L = (p1 - p0).length; R = frame_from(p1 - p0, up)
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            t = v.co.y + 0.5
            w = w0 + (w1 - w0)*t; h = h0 + (h1 - h0)*t
            v.co = V((v.co.x*w + shear[0]*t, t*L, v.co.z*h + shear[1]*t))
        b = bev*min(w0, h0, w1, h1, L) if bev < 1 else bev
        if b > 0: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, segments=1, affect='EDGES', profile=0.5, clamp_overlap=True)
        bmesh.ops.transform(bm, matrix=M.Translation(p0) @ R.to_4x4(), verts=bm.verts)
        bm.normal_update()
        return self._place(bm, mat, bone, solid, studs, tag, glyph)

    def spike(self, base, apex, w, d, up=None, mat='red', bone='Hips', studs=False, tag=None, solid=False, twist=None):
        """Pyramid: rectangular base (w lateral x d along 'up'-perp axis) at base, point at apex."""
        base, apex = V(base), V(apex); ax = (apex - base).normalized()
        ref = V(up) if up else (V((0, 1, 0)) if abs(ax.y) < 0.9 else V((1, 0, 0)))
        a = (ref - ax*ref.dot(ax)).normalized(); b = ax.cross(a)
        if twist is not None: b, a = V(twist).normalized(), ax.cross(V(twist).normalized())
        bm = bmesh.new()
        cs = [bm.verts.new(base + a*sa*d/2 + b*sb*w/2) for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        tip = bm.verts.new(apex)
        bm.faces.new(cs[::-1])
        for i in range(4): bm.faces.new((cs[i], cs[(i+1) % 4], tip))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.normal_update()
        return self._place(bm, mat, bone, solid, studs, tag)

    def poly(self, pts, thick, mat='red', bone='Hips', studs=None, tag=None, solid=False, pivot=None, raise_by=0.3):
        """Fan-triangulated polygon (3-D points, need not be planar), solidified to 'thick'."""
        bm = bmesh.new(); vs = [bm.verts.new(V(p)) for p in pts]
        if pivot is None:
            for i in range(1, len(vs)-1): bm.faces.new((vs[0], vs[i], vs[i+1]))
        else:
            if pivot == 'raised':
                c = sum((v.co for v in vs), V())/len(vs)
                nrm = V()
                for i in range(len(vs)): nrm += (vs[i].co - c).cross(vs[(i+1) % len(vs)].co - c)
                pivot = c + nrm.normalized()*raise_by
            pv = bm.verts.new(V(pivot))
            for i in range(len(vs)): bm.faces.new((pv, vs[i], vs[(i+1) % len(vs)]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        if thick > 0:
            for v in bm.verts: v.co -= v.normal*0  # keep
            bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=thick)
        bm.normal_update()
        panel = None
        if studs and studs.get('panel'):
            studs = dict(studs); studs.pop('panel'); panel = studs; studs = None
        pid = self._place_keep(bm, mat, bone, solid, studs, tag)
        if panel: self._panel_studs(pts, pivot, thick, pid, mat, bone, panel)
        return pid

    def _place_keep(self, bm, mat, bone, solid, studs, tag):
        return self._place(bm, mat, bone, solid, studs, tag)

    def _panel_studs(self, pts, pivot, thick, pid, host_mat, bone, o):
        """Grid of studs over a fan panel (outline pts around 'pivot'), on both faces."""
        pts = [V(p) for p in pts]; pv = V(pivot)
        c = sum(pts, V())/len(pts)
        n = V()
        for i in range(len(pts)): n += (pts[i] - c).cross(pts[(i+1) % len(pts)] - c)
        n.normalize()
        e1 = (pts[1] - pts[0]); e1 = (e1 - n*e1.dot(n)).normalized(); e2 = n.cross(e1)
        P2 = [((p - c).dot(e1), (p - c).dot(e2)) for p in pts]
        sp = o['spacing']; xs = [q[0] for q in P2]; ys = [q[1] for q in P2]
        x = min(xs) + sp*0.5
        while x < max(xs):
            y = min(ys) + sp*0.5
            while y < max(ys):
                jx = x + (self.rng.random() - 0.5)*sp*0.25; jy = y + (self.rng.random() - 0.5)*sp*0.25
                if _inside_poly(jx, jy, P2, o['size']*0.9) and self.rng.random() < o['keep']:
                    q = c + e1*jx + e2*jy
                    # lift onto the fan surface: find the fan triangle under q
                    for i in range(len(pts)):
                        a, b = pts[i], pts[(i+1) % len(pts)]
                        tn = (a - pv).cross(b - pv)
                        if tn.length < 1e-9: continue
                        tn.normalize()
                        hit = _ray_tri(q - n*5, n, pv, a, b)
                        if hit is None: continue
                        if tn.dot(n) < 0: tn = -tn
                        for sgn in (1, -1):
                            self.point_jobs.append(dict(p=hit + tn*sgn*thick/2, n=tn*sgn, e1=e1, pid=pid,
                                                        mat=o.get('mat', host_mat), bone=bone, size=o['size'],
                                                        h=o.get('height', 0.05)))
                        break
                y += sp
            x += sp

    def prism(self, c, R, pts2d, thick, mat='red', bone='Hips', bev=0.06, studs=True, glyph=None, solid=True, tag=None):
        """Polygon in the local (y,z) plane, extruded along local x by 'thick' (centred), placed at c with rotation R."""
        bm = bmesh.new()
        vs = [bm.verts.new(V((-thick/2, y, z))) for y, z in pts2d]
        f = bm.faces.new(vs)
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        nv = [e for e in r['geom'] if isinstance(e, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=V((thick, 0, 0)), verts=nv)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        if bev > 0: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=1, affect='EDGES', profile=0.5, clamp_overlap=True)
        bmesh.ops.transform(bm, matrix=M.Translation(V(c)) @ (R or M.Identity(3)).to_4x4(), verts=bm.verts)
        bm.normal_update()
        return self._place(bm, mat, bone, solid, studs, tag, glyph)

    def bipyramid(self, outline, pivot_a, pivot_b, mat='red', bone='Hips', tag=None):
        """Closed faceted blade: an outline loop with a fan to each of two pivots (one per side)."""
        bm = bmesh.new(); vs = [bm.verts.new(V(p)) for p in outline]
        pa, pb = bm.verts.new(V(pivot_a)), bm.verts.new(V(pivot_b)); n = len(vs)
        for i in range(n):
            bm.faces.new((pa, vs[i], vs[(i+1) % n])); bm.faces.new((pb, vs[(i+1) % n], vs[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.normal_update()
        return self._place(bm, mat, bone, True, None, tag)

    # ---------- glowing inlays ----------
    def _glyph_on(self, bm, pid, bone, name='spiral', dir=(1, 0, 0), scale=0.4, angle=0.0, width=0.11, flip=False, core='glow', rim='glow_rim'):
        d = V(dir).normalized()
        big = [f for f in bm.faces if f.calc_area() > 0.05]
        f = max(big, key=lambda f: f.normal.dot(d))
        n = f.normal.copy(); c = f.calc_center_median()
        e1 = (f.calc_tangent_edge()).normalized()
        upw = V((0, 0, 1)) - n*n.z
        if upw.length > 0.3: e2 = upw.normalized(); e1 = e2.cross(n)
        else: e2 = n.cross(e1)
        ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        def P(x, y, h):
            if flip: x = -x
            x, y = x*ca - y*sa, x*sa + y*ca
            return c + e1*x*scale + e2*y*scale + n*h
        R = M((e1, e2, n)).transposed()
        for line in GLYPHS[name]:
            for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
                a, b = P(x0, y0, 0), P(x1, y1, 0); seg = b - a
                for wd, h, m in ((width*1.9, 0.022, rim), (width, 0.045, core)):
                    t = seg.normalized(); L = seg.length + wd
                    Rf = M((t.cross(n), t, n)).transposed()
                    cc = (a + b)/2 + n*(h/2 - 0.005)
                    bmg = bmesh.new(); bmesh.ops.create_cube(bmg, size=1.0)
                    bmesh.ops.scale(bmg, vec=V((wd, L, h)), verts=bmg.verts)
                    bmesh.ops.delete(bmg, geom=[q for q in bmg.faces if q.normal.z < -0.9], context='FACES_ONLY')
                    bmesh.ops.transform(bmg, matrix=M.Translation(cc) @ Rf.to_4x4(), verts=bmg.verts)
                    bmg.normal_update(); self._commit(bmg, m, bone, False, 'glow'); bmg.free()
        return (c, n, scale*1.35)

    # ---------- studs ----------
    def resolve_studs(self):
        made = 0
        for j in self.stud_jobs:
            pts, n = j['pts'], j['n']; sp = j['spacing']
            e1 = (pts[1] - pts[0]); 
            # use the longest edge for the grid direction
            best = max(range(len(pts)), key=lambda i: (pts[(i+1) % len(pts)] - pts[i]).length)
            e1 = (pts[(best+1) % len(pts)] - pts[best]).normalized(); e2 = n.cross(e1)
            c = sum(pts, V()) / len(pts)
            P2 = [((p - c).dot(e1), (p - c).dot(e2)) for p in pts]
            xs = [p[0] for p in P2]; ys = [p[1] for p in P2]
            marg = j['size']*0.62
            nx = max(1, int((max(xs) - min(xs) - 2*marg)/sp) + 1); ny = max(1, int((max(ys) - min(ys) - 2*marg)/sp) + 1)
            cx = (max(xs) + min(xs))/2; cy = (max(ys) + min(ys))/2
            for ix in range(nx):
                for iy in range(ny):
                    x = cx + (ix - (nx-1)/2)*sp; y = cy + (iy - (ny-1)/2)*sp
                    if not _inside_poly(x, y, P2, marg): continue
                    if self.rng.random() > j['keep']: continue
                    p = c + e1*x + e2*y
                    if j['zone']:
                        zc, zn, zr = j['zone']
                        if (p - zc).length < zr and n.dot(zn) > 0.7: continue
                    s = j['size']*(0.85 + 0.3*self.rng.random()); h = j['h']
                    top = p + n*(h + 0.01)
                    if self.inside(top, skip=j['pid'], margin=0.0) or self.inside(p + n*0.02, skip=j['pid']): continue
                    R = M((e1, e2, n)).transposed()
                    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
                    # drop the bottom face to save triangles
                    bmesh.ops.scale(bm, vec=V((s, s, h + 0.03)), verts=bm.verts)
                    for v in bm.verts:
                        if v.co.z > 0: v.co.x *= self.stud_taper; v.co.y *= self.stud_taper
                    bot = [f for f in bm.faces if f.normal.z < -0.9]
                    bmesh.ops.delete(bm, geom=bot, context='FACES_ONLY')
                    bmesh.ops.transform(bm, matrix=M.Translation(p + n*((h + 0.03)/2 - 0.03)) @ R.to_4x4(), verts=bm.verts)
                    bm.normal_update(); self._commit(bm, self.stud_mat.get(j['mat'], j['mat']), j['bone'], False, 'stud')
                    bm.free(); made += 1
        self.stud_jobs = []
        for j in self.point_jobs:
            p, n = j['p'], j['n']; e1 = (j['e1'] - n*j['e1'].dot(n)).normalized(); e2 = n.cross(e1)
            if self.inside(p + n*(j['h'] + 0.01), skip=j['pid']): continue
            s = j['size']*(0.9 + 0.2*self.rng.random()); h = j['h']
            bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=V((s, s, h + 0.03)), verts=bm.verts)
            for v in bm.verts:
                if v.co.z > 0: v.co.x *= self.stud_taper; v.co.y *= self.stud_taper
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.9], context='FACES_ONLY')
            R = M((e1, e2, n)).transposed()
            bmesh.ops.transform(bm, matrix=M.Translation(p + n*((h + 0.03)/2 - 0.03)) @ R.to_4x4(), verts=bm.verts)
            bm.normal_update(); self._commit(bm, j['mat'], j['bone'], False, 'stud'); bm.free(); made += 1
        self.point_jobs = []
        return made

    # ---------- output ----------
    def to_object(self, name, materials):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.Vs], [], self.Fs)
        me.update()
        for m in self.mats: me.materials.append(materials[m])
        me.polygons.foreach_set('material_index', self.FM)
        a = me.attributes.new('bone', 'INT', 'FACE'); a.data.foreach_set('value', self.FB)
        a = me.attributes.new('part', 'INT', 'FACE'); a.data.foreach_set('value', self.FP)
        for p in me.polygons: p.use_smooth = False
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        return ob

def _ray_tri(o, d, a, b, c):
    e1, e2 = b - a, c - a; h = d.cross(e2); det = e1.dot(h)
    if abs(det) < 1e-12: return None
    f = 1/det; s = o - a; u = f*s.dot(h)
    if u < -1e-6 or u > 1 + 1e-6: return None
    q = s.cross(e1); v = f*d.dot(q)
    if v < -1e-6 or u + v > 1 + 1e-6: return None
    t = f*e2.dot(q)
    return o + d*t

def _inside_poly(x, y, P, marg):
    n = len(P); ins = False
    for i in range(n):
        x0, y0 = P[i]; x1, y1 = P[(i+1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0)*(x1 - x0)/(y1 - y0): ins = not ins
        # distance to edge
        dx, dy = x1 - x0, y1 - y0; L2 = dx*dx + dy*dy
        t = 0 if L2 == 0 else max(0, min(1, ((x - x0)*dx + (y - y0)*dy)/L2))
        if math.hypot(x - (x0 + t*dx), y - (y0 + t*dy)) < marg: return False
    return ins

# ---------- materials, scene, render ----------
def make_materials(pal):
    out = {}
    for k, p in pal.items():
        m = bpy.data.materials.new(k); m.use_nodes = True
        b = m.node_tree.nodes.get('Principled BSDF')
        col = srgb(p['color'])
        b.inputs['Base Color'].default_value = col
        b.inputs['Roughness'].default_value = p.get('rough', 0.55)
        if p.get('emit', 0) > 0:
            b.inputs['Emission Color'].default_value = col
            b.inputs['Emission Strength'].default_value = p['emit']
        m.diffuse_color = col
        out[k] = m
    return out

def aim_sun(so, toward):
    so.rotation_euler = V(toward).normalized().to_track_quat('Z', 'Y').to_euler()

def clouds(toward, seed=3):
    import random
    rnd = random.Random(seed)
    d = V((toward[0], toward[1], 0)).normalized()
    m = bpy.data.materials.new('cloud'); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (1, 1, 1, 1); b.inputs['Roughness'].default_value = 1.0
    b.inputs['Emission Color'].default_value = (0.85, 0.9, 1.0, 1); b.inputs['Emission Strength'].default_value = 0.55
    for i in range(6):
        ang = math.radians(-34 + i*13.5 + rnd.uniform(-4, 4)); dist = rnd.uniform(110, 150)
        dd = V((d.x*math.cos(ang) - d.y*math.sin(ang), d.x*math.sin(ang) + d.y*math.cos(ang), 0))
        c = dd*dist + V((0, 0, dist*math.tan(math.radians(rnd.uniform(6.5, 13)))))
        side = V((-dd.y, dd.x, 0)); sz = rnd.uniform(5, 8)
        for j in range(5):
            r = sz*rnd.uniform(0.55, 1.0)
            pos = c + side*rnd.uniform(-1.6, 1.6)*sz + V((0, 0, rnd.uniform(-0.1, 0.45)*sz))
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=r, location=pos)
            o = bpy.context.object; o.name = f'Cloud{i}_{j}'; o.scale = (1.4, 1.4, 0.62)
            o.data.materials.append(m)
            for pl in o.data.polygons: pl.use_smooth = True
            o.visible_shadow = False

def stage(ground=True, sky=True, white=False, sun_dir=(-0.55, -0.75, 0.9), clouds_toward=None):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes['Background']
    if white:
        bg.inputs['Color'].default_value = (1, 1, 1, 1); bg.inputs['Strength'].default_value = 1.0
    else:
        # vertical sky gradient
        tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = srgb('#8cc4ff')
        ramp.color_ramp.elements[1].position = 0.35; ramp.color_ramp.elements[1].color = srgb('#1662f0')
        nt.links.new(tc.outputs['Generated'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], ramp.inputs[0])
        nt.links.new(ramp.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.25
    if ground:
        bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0)); g = bpy.context.object; g.name = 'Baseplate'
        m = bpy.data.materials.new('baseplate'); m.use_nodes = True; nt2 = m.node_tree
        b = nt2.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.8
        br = nt2.nodes.new('ShaderNodeTexBrick'); tc2 = nt2.nodes.new('ShaderNodeTexCoord')
        br.offset = 0.0; br.inputs['Scale'].default_value = 1.0
        br.inputs['Color1'].default_value = srgb('#3daa2e'); br.inputs['Color2'].default_value = srgb('#43b133')
        br.inputs['Mortar'].default_value = srgb('#33952a'); br.inputs['Mortar Size'].default_value = 0.03
        br.inputs['Brick Width'].default_value = 0.6; br.inputs['Row Height'].default_value = 0.6
        nt2.links.new(tc2.outputs['Object'], br.inputs['Vector']); nt2.links.new(br.outputs['Color'], b.inputs['Base Color'])
        g.data.materials.append(m)
    sun = bpy.data.lights.new('Sun', 'SUN'); sun.energy = 3.4; sun.angle = math.radians(6)
    so = bpy.data.objects.new('Sun', sun); sc.collection.objects.link(so)
    aim_sun(so, sun_dir)
    if clouds_toward is not None: clouds(clouds_toward)
    return so

def camera(loc, target, lens=50, ortho=None, name='Cam'):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new(name); co = bpy.data.objects.new(name, cd); sc.collection.objects.link(co)
    co.location = V(loc)
    co.rotation_euler = (V(target) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
    if ortho: cd.type = 'ORTHO'; cd.ortho_scale = ortho
    else: cd.lens = lens
    cd.clip_end = 1000
    sc.camera = co
    return co

def setup_render(res=(1536, 1024), samples=48, bloom=True, transparent=False):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.view_settings.view_transform = 'Standard'
    sc.cycles.max_bounces = 4
    if bloom:
        ng = bpy.data.node_groups.new('Comp', 'CompositorNodeTree')
        ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl = ng.nodes.new('CompositorNodeRLayers'); gl = ng.nodes.new('CompositorNodeGlare'); out = ng.nodes.new('NodeGroupOutput')
        try:
            gl.inputs['Type'].default_value = 'Bloom'
            gl.inputs['Threshold'].default_value = 1.2
            gl.inputs['Strength'].default_value = 0.35
            gl.inputs['Size'].default_value = 0.5
        except Exception as e: print('glare cfg', e)
        ng.links.new(rl.outputs['Image'], gl.inputs['Image']); ng.links.new(gl.outputs['Image'], out.inputs[0])
        sc.compositing_node_group = ng
        sc.render.use_compositing = True

def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
