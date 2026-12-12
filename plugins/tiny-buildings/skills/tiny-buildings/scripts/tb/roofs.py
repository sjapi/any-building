"""Roofs over any footprint ring.

Pitched roofs (hipped, pyramid, mansard) are distance roofs: the height of a point is eaves + g(distance to the
footprint edge). That equals the straight-skeleton hip roof on convex footprints and gives clean ridges and valleys on
L, U and courtyard shapes. The roof is cut into the regions closest to each wall segment (a sampled medial axis),
simplified as one coverage, so every facet is a flat plane and neighbouring facets share their edges (no cracks).
Gable and shed roofs are planes across the minimum rotated rectangle. Domes, onions and cones are lathes.
"""
import math

import numpy as np
import shapely
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union

from .geo import edges, mrr_axes
from .mesh import Face, _polys


def profile(kind, pitch_deg, cap=None, mansard=None):
    """g(d) for a distance d from the eave line, plus its breakpoints."""
    t = math.tan(math.radians(pitch_deg))
    if kind == 'mansard':
        steep = math.tan(math.radians(mansard.get('lower_pitch', 70)))
        h = mansard.get('height', 3.0)
        d1 = h / steep
        top = math.tan(math.radians(mansard.get('upper_pitch', 15)))

        def g(d):
            return steep * d if d <= d1 else h + top * (d - d1)
        bps = [d1]
    else:
        def g(d):
            return t * d
        bps = []
    if cap is not None:
        g0 = g

        def g(d, g0=g0):
            return min(g0(d), cap)
        # breakpoint where g0 reaches the cap (search; g0 is monotone)
        lo, hi = 0.0, 500.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if g0(mid) < cap:
                lo = mid
            else:
                hi = mid
        bps.append(lo)
    return g, sorted(bps)


def _facets(poly, step=0.35):
    """Regions of the polygon closest to each boundary segment, as a simplified coverage: [(segment index, region)]."""
    ring = list(poly.exterior.coords)[:-1]
    segs = [(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring))]
    pts, owner = [], []
    for i, (a, b) in enumerate(segs):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(2, int(L / step))
        for k in range(n):
            f = (k + 0.5) / n
            pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            owner.append(i)
    for hole in poly.interiors:                       # courtyards: their own segments, indices after the outer ring
        hr = list(hole.coords)[:-1]
        base = len(segs)
        for i in range(len(hr)):
            a, b = hr[i], hr[(i + 1) % len(hr)]
            segs.append((a, b))
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(2, int(L / step))
            for k in range(n):
                f = (k + 0.5) / n
                pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
                owner.append(base + i)
    mp = MultiPoint(pts)
    vor = shapely.voronoi_polygons(mp, extend_to=poly.buffer(5))
    cells = {}
    tree_pts = np.array(pts)
    for cell in vor.geoms:
        c = cell.representative_point()
        # the generating point is the one inside the cell (voronoi order is not guaranteed)
        inside = [k for k in np.argsort(np.hypot(tree_pts[:, 0] - c.x, tree_pts[:, 1] - c.y))[:6] if cell.contains(Point(pts[k]))]
        k = inside[0] if inside else int(np.argmin(np.hypot(tree_pts[:, 0] - c.x, tree_pts[:, 1] - c.y)))
        cells.setdefault(owner[k], []).append(cell)
    regions = []
    for i, cs in cells.items():
        try:
            r = unary_union(cs).intersection(poly)
        except Exception:                   # GEOS topology trouble: snap and retry
            r = unary_union([c.buffer(0) for c in cs]).buffer(0).intersection(poly.buffer(0))
        if not r.is_empty and r.area > 0.01:
            regions.append((i, r))
    geoms = [r for _, r in regions]
    try:
        simp = shapely.coverage_simplify(geoms, tolerance=step * 1.2, simplify_boundary=False)
        regions = [(i, g) for (i, _), g in zip(regions, simp)]
    except Exception:
        pass
    return segs, regions


def _rings_segments(poly):
    """[(a, b, n_in)] for every edge of every ring; n_in points into the building (left normal of an oriented ring)."""
    out = []
    for ring in [poly.exterior, *poly.interiors]:
        pts = list(ring.coords)[:-1]
        k = len(pts)
        segs = []
        for i in range(k):
            a, b = pts[i], pts[(i + 1) % k]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L > 1e-6:
                segs.append((a, b, (-(b[1] - a[1]) / L, (b[0] - a[0]) / L)))
        out.append(segs)
    return out


def _velocity(n1, n2):
    """Speed vector of a wavefront vertex between edges with inward normals n1, n2 (straight skeleton)."""
    d = 1 + n1[0] * n2[0] + n1[1] * n2[1]
    sx, sy = n1[0] + n2[0], n1[1] + n2[1]
    if d < 0.02:
        m = math.hypot(sx, sy) or 1.0
        return (sx / m * 15, sy / m * 15)
    return (sx / d, sy / d)


def skeleton_regions(poly):
    """Approximate straight skeleton: [(a, n_in, region)] - every region is planar under a distance roof.
    Each edge sweeps a wedge between the paths of its two end vertices; overlaps go to the lowest plane."""
    far = 4 * math.sqrt(poly.area) + 50
    cand = []
    for segs in _rings_segments(poly):
        k = len(segs)
        for i, (a, b, n) in enumerate(segs):
            va = _velocity(segs[i - 1][2], n)
            vb = _velocity(n, segs[(i + 1) % k][2])
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            c = (vb[0] - va[0]) * t[0] + (vb[1] - va[1]) * t[1]
            T = far
            if c < -1e-9:
                T = min(far, L / -c)
            pa = (a[0] + va[0] * T, a[1] + va[1] * T)
            pb = (b[0] + vb[0] * T, b[1] + vb[1] * T)
            w = Polygon([a, b, pb, pa] if c >= -1e-9 or T >= far else [a, b, pb])
            if not w.is_valid:
                w = w.buffer(0)
            region = w.intersection(poly)
            # keep the piece that touches the edge itself
            mid = Point((a[0] + b[0]) / 2 + n[0] * 0.02, (a[1] + b[1]) / 2 + n[1] * 0.02)
            pieces = _polys(region)
            touch = [p for p in pieces if p.distance(mid) < 0.05]
            if touch:
                cand.append((a, n, unary_union(touch)))
    out = []
    for j, (a, n, rj) in enumerate(cand):
        r = rj
        for k, (ak, nk, rk) in enumerate(cand):
            if k == j or not r.intersects(rk):
                continue
            # where plane k is lower than plane j: (p - ak).nk < (p - a).n  ->  p.(nk - n) < ak.nk - a.n
            w = (nk[0] - n[0], nk[1] - n[1])
            cst = ak[0] * nk[0] + ak[1] * nk[1] - a[0] * n[0] - a[1] * n[1]
            hp = _halfplane(w, cst, poly.bounds, tie=k < j)
            if hp is None:
                continue
            r = r.difference(rk.intersection(hp))
            if r.is_empty:
                break
        if not r.is_empty and r.area > 1e-3:
            out.append((a, n, r))
    return out


def _halfplane(w, c, bounds, tie=False):
    """Polygon {p : p.w < c} over the bounds (None when empty)."""
    x0, y0, x1, y1 = bounds
    x0, y0, x1, y1 = x0 - 10, y0 - 10, x1 + 10, y1 + 10
    m = math.hypot(*w)
    if m < 1e-9:
        return box(x0, y0, x1, y1) if (c > 0 or (tie and c >= -1e-9)) else None
    ux, uy = w[0] / m, w[1] / m
    d = c / m - (1e-7 if not tie else -1e-7)
    R = 2 * math.hypot(x1 - x0, y1 - y0) + abs(d)
    px, py = ux * d, uy * d                      # a point on the line p.u = d
    tx, ty = -uy, ux
    return Polygon([(px + tx * R, py + ty * R), (px - tx * R, py - ty * R),
                    (px - tx * R - ux * R, py - ty * R - uy * R), (px + tx * R - ux * R, py + ty * R - uy * R)])


def distance_roof(mesh, poly, base_z, g, bps, m, step=0.35, clip=None):
    """Hipped / pyramid / mansard roof over poly from base_z (the eave line height)."""
    from shapely.geometry.polygon import orient
    poly = orient(poly, 1.0)
    try:
        regions = skeleton_regions(poly)
        cover = sum(r.area for _, _, r in regions)
        if abs(cover - poly.area) > 0.02 * poly.area:
            raise ValueError(f'skeleton covers {cover:.0f} of {poly.area:.0f} m2')
    except Exception as e:  # fall back to the sampled medial axis
        print(f'  roof: straight-skeleton approximation failed ({e}); using the sampled version')
        segs, regs = _facets(poly, step)
        regions = []
        for i, reg in regs:
            a, b = segs[i]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            nin = (-(b[1] - a[1]) / L, (b[0] - a[0]) / L)
            if not poly.contains(Point((a[0] + b[0]) / 2 + nin[0] * 0.05, (a[1] + b[1]) / 2 + nin[1] * 0.05)):
                nin = (-nin[0], -nin[1])
            regions.append((a, nin, reg))
    for a, nin, reg in regions:
        pieces = [reg]
        for d in bps:                                    # split the facet where the profile bends
            hp = _halfplane(nin, a[0] * nin[0] + a[1] * nin[1] + d, poly.bounds)
            nxt = []
            for p in pieces:
                nxt += [p.intersection(hp), p.difference(hp)]
            pieces = [p for p in nxt if not p.is_empty and p.area > 1e-3]
        if clip is not None:
            pieces = [q for p in pieces for q in _polys(p.intersection(clip)) if q.area > 1e-3]
        for p in pieces:
            def zp(x, y, a=a, nin=nin):
                d = (x - a[0]) * nin[0] + (y - a[1]) * nin[1]
                return base_z + g(max(0.0, d))
            mesh.fill_fn(m, p, zp)
    return lambda x, y: base_z + g(poly.boundary.distance(Point(x, y)))


def gable_fn(poly, base_z, pitch_deg, axis=None, shed=False):
    """z(x, y) of a gable (or shed) roof over poly's minimum rectangle; axis 'long' | 'short' ridge direction."""
    ux, uy, c, l0, l1 = mrr_axes(poly)
    if axis == 'short':
        ux, uy, l0, l1 = uy, (-ux[0], -ux[1]), l1, l0
    t = math.tan(math.radians(pitch_deg))
    half = l1 / 2

    def z(x, y):
        v = (x - c[0]) * uy[0] + (y - c[1]) * uy[1]
        if shed:
            return base_z + t * max(0.0, v + half)
        return base_z + t * max(0.0, half - abs(v))
    return z, ux, uy, c, l0, l1


def gable_roof(mesh, poly, base_z, pitch_deg, m, axis=None, shed=False):
    z, ux, uy, c, l0, l1 = gable_fn(poly, base_z, pitch_deg, axis, shed)
    if shed:
        mesh.fill_fn(m, poly, z)
        return z
    far = 1e4
    side = Polygon([(c[0] - ux[0] * far, c[1] - ux[1] * far), (c[0] + ux[0] * far, c[1] + ux[1] * far),
                    (c[0] + ux[0] * far + uy[0] * far, c[1] + ux[1] * far + uy[1] * far),
                    (c[0] - ux[0] * far + uy[0] * far, c[1] - ux[1] * far + uy[1] * far)])
    for half in (poly.intersection(side), poly.difference(side)):
        mesh.fill_fn(m, half, z)
    return z


def gable_walls(mesh, poly, base_z, zf, m):
    """Close the wall between the eave line and a roof that rises above it at the wall (gable ends)."""
    for a, b, n in edges(poly):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        k = max(2, int(L / 0.5))
        pts = [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(k + 1)]
        zs = [zf(*p) - base_z for p in pts]
        if max(zs) < 0.02:
            continue
        # keep the ridge vertex exact: merge collinear samples
        keep = [0]
        for i in range(1, k):
            z0, z1, z2 = zs[keep[-1]], zs[i], zs[i + 1]
            if abs((z1 - z0) - (z2 - z1) * (i - keep[-1])) > 1e-4:
                keep.append(i)
        keep.append(k)
        for i, j in zip(keep, keep[1:]):
            p, q = pts[i], pts[j]
            if zs[i] < 1e-3 and zs[j] < 1e-3:
                continue
            mesh.quad(m, (p[0], p[1], base_z), (q[0], q[1], base_z), (q[0], q[1], base_z + zs[j]), (p[0], p[1], base_z + zs[i]))


def eave_trim(mesh, poly, z, m, depth=0.18):
    """A thin fascia band around an overhanging roof edge."""
    for a, b, n in edges(poly):
        mesh.quad(m, (a[0], a[1], z - depth), (b[0], b[1], z - depth), (b[0], b[1], z), (a[0], a[1], z))


def lathe_roof(mesh, cx, cy, r, z0, h, kind, m, n=16):
    if kind == 'dome':
        prof = [(math.sin(math.pi / 2 * k / 6), math.cos(math.pi / 2 * k / 6)) for k in range(7)]
    elif kind == 'onion':
        prof = [(0, 1.0), (0.12, 1.18), (0.3, 1.25), (0.48, 1.1), (0.65, 0.75), (0.8, 0.38), (0.92, 0.14), (1.0, 0.0)]
    elif kind == 'cone':
        prof = [(0, 1.0), (1.0, 0.0)]
    else:
        raise ValueError(kind)
    mesh.lathe(m, cx, cy, z0, z0 + h, r, prof, n=n)
    mesh.fill(m, Point(cx, cy).buffer(r * max(k for _, k in prof), resolution=max(2, n // 4)), z0)


def parapet(mesh, poly, z0, h, m, w=0.25, m_top=None):
    ring = poly.difference(poly.buffer(-w, join_style='mitre'))
    for p in _polys(ring):
        mesh.prism(m, p, z0, z0 + h, top=m_top or m)
