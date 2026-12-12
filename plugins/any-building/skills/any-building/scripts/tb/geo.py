"""Local ENU frame and footprint helpers.

The model frame is a plain local East-North-Up frame in metres centred on the building: x = east, y = north,
z = up. glTF wants Y up, so mesh.py maps (x, y, z) -> (x, z, -y) when it writes the file.
"""
import math

from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.geometry.polygon import orient

A, E2 = 6378137.0, 0.00669437999014
DEG = math.pi / 180


class ENU:
    """Equirectangular projection around an origin with WGS84 radii (good to a few cm over a few hundred metres)."""

    def __init__(self, lat, lon):
        self.lat, self.lon = float(lat), float(lon)
        s = math.sin(self.lat * DEG)
        w = 1 - E2 * s * s
        self.m_lat = A * (1 - E2) / w ** 1.5 * DEG
        self.m_lon = A / math.sqrt(w) * math.cos(self.lat * DEG) * DEG

    def to_local(self, lon, lat):
        return ((lon - self.lon) * self.m_lon, (lat - self.lat) * self.m_lat)

    def to_lonlat(self, x, y):
        return (self.lon + x / self.m_lon, self.lat + y / self.m_lat)


def clean_polygon(poly, simplify=0.25):
    """Valid, counter-clockwise outer ring, near-collinear vertices removed."""
    if not poly.is_valid:
        poly = poly.buffer(0)
    if isinstance(poly, MultiPolygon):
        poly = max(poly.geoms, key=lambda g: g.area)
    if simplify:
        poly = poly.simplify(simplify, preserve_topology=True)
    if not poly.exterior.is_ccw or any(r.is_ccw for r in poly.interiors):
        poly = orient(poly, 1.0)
    return poly


def edges(poly):
    """[(a, b, n_out)] for every wall of a polygon: the outer ring (counter-clockwise) first, then the courtyard
    rings (clockwise). n_out is the unit normal pointing away from the solid (into the street or the courtyard)."""
    out = []
    for ring in [poly.exterior, *poly.interiors]:
        pts = list(ring.coords)[:-1]
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            if L < 1e-6:
                continue
            out.append((a, b, (dy / L, -dx / L)))   # solid on the left: the right-hand normal points out
    return out


def edge_ends(poly):
    """Per edge (same order as edges()): (+1 / -1, +1 / -1) for a convex / reflex corner at its start and end."""
    out = []
    for ring in [poly.exterior, *poly.interiors]:
        pts = list(ring.coords)[:-1]
        pts = [p for i, p in enumerate(pts) if math.dist(p, pts[(i + 1) % len(pts)]) >= 1e-6]
        k = len(pts)
        sign = []
        for i in range(k):
            p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % k]
            cr = (p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])
            sign.append(1 if cr > 0 else -1)
        out += [(sign[i], sign[(i + 1) % k]) for i in range(k)]
    return out


def compass(n):
    """Compass word for the direction an outward normal faces."""
    ang = (math.degrees(math.atan2(n[0], n[1])) + 360) % 360
    names = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
    return names[int((ang + 22.5) // 45) % 8], round(ang)


def street_edge(a, b, n, roads, reach=18.0, min_len=4.0):
    """Name/kind of a road that runs roughly parallel in front of wall a-b within `reach` m, else None.
    roads: [(LineString, tags)] in local metres."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    if L < min_len:
        return None
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    best = None
    for f in (0.25, 0.5, 0.75):
        m = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        probe = LineString([(m[0] + n[0] * 0.5, m[1] + n[1] * 0.5), (m[0] + n[0] * reach, m[1] + n[1] * reach)])
        for line, tags in roads:
            if not line.intersects(probe.buffer(1.5)):
                continue
            p = line.interpolate(line.project(Point(m)))
            q = line.interpolate(min(line.length, line.project(p) + 2.0))
            d = (q.x - p.x, q.y - p.y)
            dl = math.hypot(*d)
            if dl > 0 and abs(d[0] * t[0] + d[1] * t[1]) / dl > 0.75:
                dist = Point(m).distance(line)
                if best is None or dist < best[0]:
                    best = (dist, tags)
    return best[1] if best else None


def covered_runs(a, b, n, blockers, step=0.25):
    """Split wall a-b into runs [(s0, s1, lo)] where lo is the height up to which a blocker (polygon, height)
    standing against the wall hides it (0 where nothing does)."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    if L < 1e-6:
        return []
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    k = max(1, int(L / step))
    vals = []
    for i in range(k):
        s = (i + 0.5) * L / k
        p = Point(a[0] + t[0] * s + n[0] * 0.35, a[1] + t[1] * s + n[1] * 0.35)
        h = 0.0
        for poly, height in blockers:
            if height > h and poly.contains(p):
                h = height
        vals.append(h)
    runs = []
    for i, h in enumerate(vals):
        s0, s1 = i * L / k, (i + 1) * L / k
        if runs and abs(runs[-1][2] - h) < 1e-6:
            runs[-1][1] = s1
        else:
            runs.append([s0, s1, h])
    # drop slivers shorter than 0.6 m by merging them into the neighbour on the left
    merged = []
    for r in runs:
        if merged and r[1] - r[0] < 0.6:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    if len(merged) > 1 and merged[0][1] - merged[0][0] < 0.6:
        merged[1][0] = merged[0][0]
        merged.pop(0)
    return [tuple(r) for r in merged]


def mrr_axes(poly):
    """Long axis unit vector, short axis unit vector, centre, long length, short length of the minimum rectangle."""
    mrr = poly.minimum_rotated_rectangle
    xy = list(mrr.exterior.coords)[:4]
    e0 = (xy[1][0] - xy[0][0], xy[1][1] - xy[0][1])
    e1 = (xy[2][0] - xy[1][0], xy[2][1] - xy[1][1])
    l0, l1 = math.hypot(*e0), math.hypot(*e1)
    if l0 < l1:
        e0, e1, l0, l1 = e1, e0, l1, l0
    ux = (e0[0] / l0, e0[1] / l0)
    uy = (-ux[1], ux[0])
    c = mrr.centroid
    return ux, uy, (c.x, c.y), l0, l1


def rect_polygon(cx, cy, w, d, angle_deg=0.0):
    a = math.radians(angle_deg)
    ux, uy = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    pts = [(cx + ux[0] * sx * w / 2 + uy[0] * sy * d / 2, cy + ux[1] * sx * w / 2 + uy[1] * sy * d / 2)
           for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return orient(Polygon(pts), 1.0)


def ngon(cx, cy, r, n, rot_deg=0.0):
    a0 = math.radians(rot_deg)
    return orient(Polygon([(cx + r * math.cos(a0 + 2 * math.pi * k / n), cy + r * math.sin(a0 + 2 * math.pi * k / n))
                           for k in range(n)]), 1.0)
