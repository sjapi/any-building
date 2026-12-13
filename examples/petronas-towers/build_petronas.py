"""Petronas Twin Towers (Menara Berkembar Petronas), Kuala Lumpur.

Evidence: OSM way/279944536 + 25 building:part ways (tier outlines and heights per tower), Wikimedia Commons photos
(File:Kuala Lumpur's Petronas Towers - panoramio.jpg, File:The Petronas Towers (18951739856).jpg), Esri World
Imagery (leans heavily at this height: used only to confirm the two towers + bustles layout).

Massing notes
- Two identical towers, 8-point star plans (two rotated squares with arcs in the inner corners) - OSM parts.
- Each tower: glass tiers stepping back at 240 / 295 / 325 / 355 / 370 m (OSM heights); stainless crown of
  octagonal rings 380 / 390 / 400 / 410 m, a ball and a needle to 452 m (OSM 452 part, photos).
- Facade: dark blue-grey glass ribbons with continuous stainless sunshade bands (photos). Floor ~4.2 m
  (88 floors / ~375 m); bands are drawn every 2 floors at high detail, coarser at lower LOD.
- Each tower has a round "bustle" annex of two overlapping drums, 175 and 185 m (OSM parts).
- Skybridge: OSM part 170-180 m (levels 41-42), glass between steel decks, carried by a two-legged V/arch
  that springs from the towers ~48 m lower (photos).
- Unknown/simplified: lobby and podium (Suria KLCC mall is a separate building, not modelled), vertical mullions,
  pinnacle rings at each setback, exact ball / needle radii.
"""
from tb.api import *
import shapely
from shapely.geometry.polygon import orient
from shapely.geometry import LineString

m = Model(__file__, 'Petronas Twin Towers', city='Kuala Lumpur',
          colors={'wall': '#4a5a64', 'glass': '#34434d', 'roof': '#b8bcbf', 'roof_flat': '#a9aeb1',
                  'trim': '#cdd1d3', 'frame': '#d6d9db'},
          evidence=[{'type': 'osm', 'source': 'OpenStreetMap', 'title': 'way/279944536 and 25 building:part ways',
                     'used_for': 'tier outlines, tier heights, bustles, skybridge level'},
                    {'type': 'photo', 'source': 'Wikimedia Commons',
                     'title': "File:Kuala Lumpur's Petronas Towers - panoramio.jpg",
                     'used_for': 'setback profile, steel bands, crown, ball and needle, glass colour'},
                    {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:The Petronas Towers (18951739856).jpg',
                     'used_for': 'skybridge and its V legs, bustles'},
                    {'type': 'imagery', 'source': 'Esri World Imagery', 'used_for': 'layout check only (strong lean)'}],
          limits='Podium/lobby and Suria KLCC mall not modelled; steel sunshades drawn every 2 floors, mullions and '
                 'setback pinnacles omitted; ball and needle sizes estimated from photos.',
          max_triangles=40000)
steel = m.color('steel', '#c9cdd0')
fp = m.footprint('osm')

LOD = m.lod
SIMP = {2: 0.5, 1: 0.8, 0: 1.2}[LOD]
FLOOR = 4.2
BAND_EVERY = {2: 2, 1: 3, 0: 5}[LOD] * FLOOR     # vertical pitch of the steel sunshade bands
BAND_H = {2: 3.2, 1: 4.0, 0: 5.0}[LOD]    # sunshade + spandrel read as one silver band
RECESS = 0.6                                      # glass sits this far behind the band face


# ---------- helpers ------------------------------------------------------------------------------------------------
def polys(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == 'Polygon':
        return [orient(g, 1.0)]
    return [orient(p, 1.0) for p in getattr(g, 'geoms', []) if p.geom_type == 'Polygon' and p.area > 0.05]


def hfill(role, g, z, up=True):
    """Horizontal polygon facing up or down."""
    for p in polys(g):
        for t in shapely.constrained_delaunay_triangles(p).geoms:
            a, b, c = list(t.exterior.coords)[:3]
            ccw = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0
            if ccw != up:
                b, c = c, b
            m.tri(role, (a[0], a[1], z), (b[0], b[1], z), (c[0], c[1], z))


def walls(role, g, z0, z1, holes=False):
    for p in polys(g):
        rings = [p.exterior] + (list(p.interiors) if holes else [])
        for r in rings:
            pts = list(r.coords)
            for a, b in zip(pts, pts[1:]):
                m.quad(role, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1))


def band(outer, core, z0, z1, role=steel):
    """Projecting ring: outer face + top + underside (the inner face is hidden by the glass core)."""
    ring = outer.difference(core)
    walls(role, outer, z0, z1)
    hfill(role, ring, z1, up=True)
    hfill(role, ring, z0, up=False)


def banded_volume(outline, z0, z1, cut=None, top_band=True):
    """Glass core with stainless sunshade bands every BAND_EVERY metres; `cut` removes neighbouring volumes."""
    outer = outline.simplify(SIMP)
    core = outline.buffer(-RECESS, join_style=2).simplify(SIMP)
    if cut is not None:
        outer, core = outer.difference(cut), core.difference(cut)
    walls('glass', core, z0, z1)
    z = z0 + 3.0
    while z + BAND_H < z1 - 2.0:
        band(outer, core, z, z + BAND_H)
        z += BAND_EVERY
    if top_band:
        band(outer, core, z1 - BAND_H, z1)
    return outer, core


def beam(role, p0, p1, w, h):
    """Square-ish strut between two 3D points (w across in plan, h in the vertical plane)."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0
    d /= np.linalg.norm(d)
    u = np.cross(d, [0, 0, 1.0])
    u /= np.linalg.norm(u)
    v = np.cross(u, d)
    off = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    A = [p0 + u * a * w / 2 + v * b * h / 2 for a, b in off]
    B = [p1 + u * a * w / 2 + v * b * h / 2 for a, b in off]
    c = (p0 + p1) / 2

    def q(a, b, cc, dd):
        n = np.cross(b - a, cc - a)
        if np.dot(n, (a + cc) / 2 - c) < 0:
            a, b, cc, dd = dd, cc, b, a
        m.quad(role, tuple(a), tuple(b), tuple(cc), tuple(dd))

    for i in range(4):
        j = (i + 1) % 4
        q(A[i], A[j], B[j], B[i])
    q(A[0], A[1], A[2], A[3])
    q(B[0], B[1], B[2], B[3])


# ---------- read the OSM parts ---------------------------------------------------------------------------------------
import json, os
osm = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'osm.json')))
parts = [(p['id'], p['height'], p.get('min_height') or 0.0, m.footprint('osm:' + p['id'])) for p in osm['parts']]

TOWER_IDS = {'T1': '137396348', 'T2': '137331252'}            # the 240 m base tiers named Tower 1 / Tower 2
towers = {}
for name, base_id in TOWER_IDS.items():
    base = next(p for p in parts if p[0].endswith(base_id))[3]
    c = base.centroid
    stack = sorted([p for p in parts if p[2] == 0 and p[3].centroid.distance(c) < 3.0], key=lambda p: p[1])
    bustle = sorted([p for p in parts if p[1] in (175.0, 185.0) and p[3].centroid.distance(c) < 70], key=lambda p: -p[1])
    towers[name] = dict(base=base, c=(c.x, c.y), stack=stack, bustle=bustle)

bridge_part = next(p for p in parts if p[2] > 0)              # 170-180 m skybridge

# ---------- towers ----------------------------------------------------------------------------------------------------
for name, T in towers.items():
    cx, cy = T['c']
    glass_tiers = [p for p in T['stack'] if p[1] <= 370]       # 240, 295, 325, 355, 370
    metal_tiers = [p for p in T['stack'] if p[1] > 370]        # 380, 390, 400, 410, 452
    z0, prev_core = 0.0, None
    cores = []
    for _, h, _, poly in glass_tiers:
        outer, core = banded_volume(poly, z0, h)
        cores.append((h, outer, core))
        z0 = h
    # ledges at each setback: from this tier's band face in to the next tier's glass
    for (h, outer, core), nxt in zip(cores, cores[1:] + [None]):
        inner = nxt[1] if nxt else metal_tiers[0][3]
        hfill('roof_flat', core.difference(inner), h)
        # pinnacle ring on each setback (photos: small stainless finials at every tier top)
        if nxt and LOD >= 1:
            ring = list(core.exterior.coords)[:-1]
            step = max(1, len(ring) // (16 if LOD >= 2 else 8))
            for x, y in ring[::step]:
                if not nxt[1].buffer(0.3).contains(Point(x, y)):
                    m.box(steel, x, y, 0.7, 0.7, h, h + 4.0)

    # stainless crown: OSM octagons 380 / 390 / 400 / 410 (stacked), then ball and needle to 452
    z0 = 370.0
    crown = [p for p in metal_tiers if p[1] <= 410]
    for k, (_, h, _, poly) in enumerate(crown):
        m.prism(steel, poly, z0, h)
        nxt = crown[k + 1][3] if k + 1 < len(crown) else None
        if LOD >= 1:                                        # vertical fins around each crown ring (photos)
            pts = list(orient(poly, 1.0).exterior.coords)[:-1]
            for x, y in pts:
                m.box('trim', x, y, 0.5, 0.5, z0, h + 2.5)
        z0 = h
    needle = metal_tiers[-1]
    r_ball = 2.6
    m.lathe(steel, cx, cy, 410.0, 410.0 + 2 * r_ball, r_ball,
            [(0, 0.25), (0.15, 0.75), (0.5, 1.0), (0.85, 0.75), (1, 0.25)], sides=12 if LOD >= 1 else 8)
    m.lathe(steel, cx, cy, 410.0 + 2 * r_ball - 0.2, needle[1], 0.9,
            [(0, 1.0), (0.25, 0.6), (1, 0.08)], sides=8 if LOD >= 1 else 6)

    # bustle: two overlapping drums, cut by the tower
    cut = T['base']
    done = None
    for _, h, _, poly in T['bustle']:
        c2 = cut if done is None else cut.union(done)
        outer, core = banded_volume(poly, 0.0, h, cut=c2)
        hfill('roof_flat', core, h)
        done = poly if done is None else done.union(poly)

# ---------- skybridge ---------------------------------------------------------------------------------------------
both = towers['T1']['base'].union(towers['T2']['base'])
_, bh, bz, bpoly = bridge_part
deck = bpoly.difference(both.buffer(-0.3))
walls('glass', deck.buffer(-0.4, join_style=2), bz + 1.2, bh - 1.2)
for za, zb in ((bz, bz + 1.2), (bz + 4.6, bz + 5.4), (bh - 1.2, bh)):
    walls(steel, deck, za, zb)
    hfill(steel, deck, zb, up=True)
    hfill(steel, deck, za, up=False)

# V legs: from each tower face ~48 m below the bridge up to the middle of the bridge underside
c1, c2 = np.array(towers['T1']['c']), np.array(towers['T2']['c'])
mid = (c1 + c2) / 2
z_leg = bz - 48.0
for c, T in ((c1, towers['T1']), (c2, towers['T2'])):
    hit = LineString([tuple(c), tuple(mid)]).intersection(T['base'].buffer(-RECESS).exterior)
    hp = hit if hit.geom_type == 'Point' else min(hit.geoms, key=lambda g: g.distance(Point(*mid)))
    beam(steel, (hp.x, hp.y, z_leg), (mid[0], mid[1], bz - 0.2), 1.6, 1.6)
    m.box(steel, hp.x, hp.y, 2.4, 2.4, z_leg - 1.5, z_leg + 1.0)          # bearing on the tower face
m.box(steel, mid[0], mid[1], 3.0, 3.0, bz - 2.5, bz)                       # apex joint

m.save()
