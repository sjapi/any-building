"""Cathedral of Sts Peter and Paul (Katedrala sv. Petra a Pavla), Petrov, Brno.

Evidence: OSM way/32877797 (whole outline with buttresses, chapels and sacristies) and its building:parts:
way/377366824 nave (h 40, roof 20), way/377366823 chancel (h 30, roof 10), way/377366825 block between the
towers (h 40, roof 15), way/377366826 + way/377366827 towers (h 84, pyramidal spire 40), way/962125777 ridge
turret on the chancel (h 45, roof 15). Wikimedia Commons photos (views from the south and from the city):
hall nave with tall pointed windows between stepped buttresses, steep copper-green hipped roofs, lower chancel
with a polygonal apse, two dark neo-Gothic towers (1904-09) with corner pinnacles, gablets and tall open-work
spires. The towers stand at the EAST end, between nave and chancel (OSM + photos). Esri imagery: green roofs.

Massing notes
- nave: OSM quad ~37 x 26 m, walls 20 m, hipped roof ~57 deg up to 40 m, firewall against the tower block.
- chancel: OSM quad 19 x 12 m + 3/8 apse read off the outline vertices x > 33, walls 20 m, roof to 30 m.
- tower block between the towers: walls 25 m, gable facing east (ornate gable in photos) up to 40 m.
- towers: square ~7 m, shaft to 44 m with 3 string courses, belfry openings, corner pinnacles, gablets,
  octagonal spire 40 m to 84 m (OSM).
- leftover outline pieces: area > 12 m2 = chapels / sacristies (10 m walls, hipped roofs; height a guess),
  smaller ones = buttresses (stepped, 15-17 m).
- colours: sandstone wall greyish tan (photos), copper-green roofs (photos + Esri), dark weathered tower stone.
"""
from tb.api import *
from shapely.ops import unary_union
from shapely.geometry.polygon import orient

m = Model(__file__, 'Cathedral of Sts Peter and Paul', city='Brno',
          colors={'wall': '#a8977a', 'trim': '#bcae92', 'roof': '#6c9274', 'frame': '#4a4a46',
                  'glass': '#2f3a44', 'plinth': '#7f7462', 'reveal': '#8d7f66', 'sill': '#bcae92'},
          evidence=[
              {'type': 'osm', 'source': 'OpenStreetMap way/32877797 and building:parts 377366823-377366827, 962125777',
               'used_for': 'outline, volumes and heights of nave, chancel, towers, spires, ridge turret'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Brno, katedrála sv. Petra a Pavla.jpg',
               'used_for': 'south side: window rhythm, roof shapes and colour, towers'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Brno, Petrov zezadu.JPG',
               'used_for': 'towers, pinnacles, gable between the towers'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Petrov - panoramio (2).jpg',
               'used_for': 'whole massing from the south, roof colour'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Brno, katedrála sv. Petra a Pavla - kriz.jpg',
               'used_for': 'wall stone colour'},
              {'type': 'imagery', 'source': 'Esri World Imagery', 'used_for': 'roof colour, outline check'}],
          limits='Pointed Gothic windows are drawn as round-headed arches; tracery, crockets, statues and the '
                 'open-work of the spires are simplified to solid shapes. Heights of the side chapels and '
                 'sacristies and the north side are plausible guesses. The hill is not modelled (flat ground).',
          camera={'hero_azimuth': 200, 'hero_elevation': 22})
lod = m.lod
stone_dark = m.color('tower', '#5f5a52')
spire_c = m.color('spire', '#3f403d')
gold = m.color('gold', '#c9a64a')

fp = m.footprint('osm')
nave = orient(m.footprint('osm:way/377366824'), 1)
chancel_q = orient(m.footprint('osm:way/377366823'), 1)
block = orient(m.footprint('osm:way/377366825'), 1)
towers = [orient(m.footprint('osm:way/377366826'), 1), orient(m.footprint('osm:way/377366827'), 1)]
turret = m.footprint('osm:way/962125777')

# apse: 3/8 end read off the outline vertices east of the chancel quad
apse_pts = [(36.14, -6.15), (37.17, -1.08), (36.66, 0.0), (34.27, 2.77)]
chancel = orient(Polygon(list(chancel_q.exterior.coords) + apse_pts).convex_hull, 1)

ANG = math.degrees(math.atan2(-13.61 + 10.83, 6.1 + 30.57))       # building axis from the nave's south edge
NAVE_EAVE, NAVE_TOP = 20.0, 40.0
CH_EAVE, CH_TOP = 20.0, 30.0
BLK_EAVE, BLK_TOP = 25.0, 40.0
TW_TOP, SPIRE_TOP = 44.0, 84.0


def mid(e):
    return ((e['a'][0] + e['b'][0]) / 2, (e['a'][1] + e['b'][1]) / 2)


def spire(cx, cy, r, z0, z1, sides, role, rot=0.0):
    """Pointed polygonal spire (closed at the base)."""
    pts = [(cx + r * math.cos(math.radians(rot) + 2 * math.pi * k / sides),
            cy + r * math.sin(math.radians(rot) + 2 * math.pi * k / sides)) for k in range(sides)]
    apex = (cx, cy, z1)
    for k in range(sides):
        a, b = pts[k], pts[(k + 1) % sides]
        m.tri(role, (a[0], a[1], z0), (b[0], b[1], z0), apex)
    m.fill(role, Polygon(pts), z0)


def gothic_wall(poly, z_top, pitch, sill, top_gap, w, skip_near=()):
    """Walls of a Gothic volume: tall arched windows in bays, plinth, drip course, eaves cornice."""
    corners = m.corners(poly)
    for e in m.edges(poly):
        F = m.wall(e['a'], e['b'], e['n'])
        L = e['len']
        mx, my = mid(e)
        hidden = any(Point(mx, my).buffer(0.6).intersects(o) for o in skip_near)
        holes = []
        if not hidden and L > w + 2.5:
            n = max(1, round(L / pitch))
            for c in bays(0, L, L / n, n):
                holes.append(window(F, c, sill, w=w, h=z_top - top_gap - sill, arched=True, sill=True,
                                    depth=0.45, transom=False, lod=lod))
        wall_with_holes(F, 0, L, 0, z_top, holes)
        if not hidden:
            F.slab('plinth', 0, L, 0, 1.2, 0.15, sides=(False, False), top=True)
            band(F, 0, L, sill - 0.3, height=0.3, proj=0.15, ends=corners[e['i']])
            cornice(F, 0, L, z_top, depth=0.5, kind='simple', ends=corners[e['i']], lod=lod)


others = [block] + towers
# --- nave -------------------------------------------------------------------------------------------------------
gothic_wall(nave, NAVE_EAVE, 7.2, 4.5, 2.0, 2.6, skip_near=others)
fw = [e['i'] for e in m.edges(nave) if e['faces'] == 'E']
m.roof_hipped(nave, NAVE_EAVE, pitch=57, firewalls=fw)

# --- chancel with apse -----------------------------------------------------------------------------------------
gothic_wall(chancel, CH_EAVE, 4.2, 4.0, 2.0, 2.2, skip_near=others)
fw = [e['i'] for e in m.edges(chancel) if Point(*mid(e)).distance(block) < 1.0]
zf_ch = m.roof_hipped(chancel, CH_EAVE, pitch=58, firewalls=fw)

# ridge turret (OSM h 45, roof 15): octagonal lantern on the chancel roof, then a slim spire
tx, ty = turret.centroid.x, turret.centroid.y
zt = zf_ch(tx, ty) if zf_ch else CH_TOP
m.prism('tower', circle(tx, ty, 1.1, 8, rotate=ANG), zt - 1.5, 31.5)
m.prism('trim', circle(tx, ty, 1.3, 8, rotate=ANG), 31.5, 32.0)
spire(tx, ty, 1.2, 32.0, 45.0, 8, 'spire', rot=ANG)

# --- block between the towers: walls to 25 m, ornate gable to the east ---------------------------------------
corners = m.corners(block)
for e in m.edges(block):
    F = m.wall(e['a'], e['b'], e['n'])
    L = e['len']
    holes = []
    if e['faces'] == 'E':                       # big window over the chancel roof
        holes.append(window(F, L / 2, CH_TOP - 6, w=3.2, h=BLK_EAVE - (CH_TOP - 6) - 1.0, arched=True,
                            depth=0.5, transom=False, lod=lod))
    wall_with_holes(F, 0, L, 0, BLK_EAVE, holes)
    cornice(F, 0, L, BLK_EAVE, depth=0.5, kind='simple', ends=corners[e['i']], lod=lod)
m.roof_gable(block, BLK_EAVE, pitch=math.degrees(math.atan2(BLK_TOP - BLK_EAVE, 3.5)), ridge='short')
# gable finial
for e in m.edges(block):
    if e['faces'] == 'E':
        gx, gy = mid(e)
        m.box('trim', gx, gy, 0.7, 0.7, BLK_TOP - 1, BLK_TOP + 1.5, angle=ANG)
        spire(gx, gy, 0.45, BLK_TOP + 1.5, BLK_TOP + 4.0, 4, 'trim', rot=ANG + 45)

# --- towers -------------------------------------------------------------------------------------------------------
STAGES = [12.0, 24.0, 34.0]
for tw in towers:
    corners = m.corners(tw)
    cx, cy = tw.centroid.x, tw.centroid.y
    for e in m.edges(tw):
        F = m.wall(e['a'], e['b'], e['n'])
        L = e['len']
        inner = Point(*mid(e)).distance(block) < 1.0 or Point(*mid(e)).distance(nave) < 0.8
        holes = []
        if not inner:
            holes.append(window(F, L / 2, 14.5, w=1.2, h=6.5, arched=True, depth=0.35, transom=False, lod=lod))
            holes.append(window(F, L / 2, 26.0, w=1.4, h=6.0, arched=True, depth=0.35, transom=False, lod=lod))
        # belfry: two tall openings on every face
        for c in (L * 0.32, L * 0.68):
            holes.append(window(F, c, 35.0, w=1.3, h=7.0, arched=True, depth=0.6, mullion=False,
                                transom=False, sill=True, lod=lod))
        wall_with_holes(F, 0, L, 0, TW_TOP, holes, role='tower')
        for z in STAGES:
            band(F, 0, L, z, height=0.4, proj=0.2, ends=corners[e['i']], role='trim')
        cornice(F, 0, L, TW_TOP, depth=0.6, kind='simple', ends=corners[e['i']], lod=lod)
        # corner buttresses (stepped)
        if not inner:
            for s0, s1 in ((0.0, 1.0), (L - 1.0, L)):
                F.slab('tower', s0, s1, 0, 30.0, 0.7, top=True)
                F.slab('tower', s0, s1, 30.0, 40.0, 0.35, top=True)
        # gablet (wimperg) over the belfry
        g0, g1, gz = 0.9, L - 0.9, TW_TOP
        F.t3('tower', (g0, gz, -0.1), (g1, gz, -0.1), (L / 2, gz + 8.0, -0.1))
        F.t3('tower', (g1, gz, 0.4), (g0, gz, 0.4), (L / 2, gz + 8.0, 0.4))
        F.q('tower', (g0, gz, 0.4), (g0, gz, -0.1), (L / 2, gz + 8.0, -0.1), (L / 2, gz + 8.0, 0.4))
        F.q('tower', (L / 2, gz + 8.0, 0.4), (L / 2, gz + 8.0, -0.1), (g1, gz, -0.1), (g1, gz, 0.4))
    m.fill('tower', tw, TW_TOP)
    # corner pinnacles
    for (px, py) in list(tw.exterior.coords)[:-1]:
        qx, qy = px + (cx - px) * 0.12, py + (cy - py) * 0.12
        m.box('tower', qx, qy, 1.1, 1.1, TW_TOP, TW_TOP + 6.0, angle=ANG)
        spire(qx, qy, 0.8, TW_TOP + 6.0, TW_TOP + 13.0, 4, 'spire', rot=ANG + 45)
    for e in m.edges(tw):                          # pinnacle on the top of every gablet
        F = m.wall(e['a'], e['b'], e['n'])
        px, py = F.at(e['len'] / 2, 0.15)
        spire(px, py, 0.35, TW_TOP + 7.5, TW_TOP + 11.0, 4, 'spire', rot=ANG + 45)
    # octagonal spire, 40 m (OSM roof:height)
    r_sp = 0.5 * min(e['len'] for e in m.edges(tw)) - 1.1
    m.prism('spire', circle(cx, cy, r_sp + 0.3, 8, rotate=ANG + 22.5), TW_TOP, TW_TOP + 1.0)
    spire(cx, cy, r_sp, TW_TOP + 1.0, SPIRE_TOP - 1.2, 8, 'spire', rot=ANG + 22.5)
    if lod >= 1:                                   # crocket rings / galleries on the spire
        for f in (0.25, 0.55):
            z = TW_TOP + 1 + (SPIRE_TOP - TW_TOP - 2.2) * f
            m.prism('spire', circle(cx, cy, r_sp * (1 - f) + 0.35, 8, rotate=ANG + 22.5), z, z + 0.5)
    m.box('gold', cx, cy, 0.18, 0.18, SPIRE_TOP - 1.2, SPIRE_TOP, angle=ANG)
    m.box('gold', cx, cy, 0.9, 0.16, SPIRE_TOP - 0.6, SPIRE_TOP - 0.42, angle=ANG)

# --- leftovers of the outline: chapels, sacristies, buttresses -------------------------------------------------
core = unary_union([nave, chancel, block] + towers)
rest = fp.difference(core.buffer(0.05, join_style=2))
pieces = [g for g in getattr(rest, 'geoms', [rest]) if g.area > 0.6]
for g in pieces:
    g = g.buffer(0.06, join_style=2).intersection(fp)          # touch the main walls again
    if g.geom_type != 'Polygon':
        g = max(g.geoms, key=lambda x: x.area)
    g = orient(g.simplify(0.15), 1)
    if g.area > 12:                                            # chapel / sacristy
        H = 10.0
        corners = m.corners(g)
        for e in m.edges(g):
            F = m.wall(e['a'], e['b'], e['n'])
            L = e['len']
            against = Point(*mid(e)).distance(core) < 0.3
            holes = []
            if not against and L > 3.0:
                n = max(1, round(L / 4.0))
                for c in bays(0, L, L / n, n):
                    holes.append(window(F, c, 3.0, w=1.3, h=5.0, arched=True, depth=0.3, transom=False, lod=lod))
            wall_with_holes(F, 0, L, 0, H, holes)
            if not against:
                cornice(F, 0, L, H, depth=0.35, kind='simple', ends=corners[e['i']], lod=lod)
        fw = [e['i'] for e in m.edges(g) if Point(*mid(e)).distance(core) < 0.3]
        try:
            m.roof_hipped(g, H, pitch=45, firewalls=fw or None)
        except Exception:
            m.roof_flat(g, H)
    else:                                                      # buttress, stepped back twice
        near_ch = Point(g.centroid.x, g.centroid.y).distance(chancel) < 2.5
        top = 16.0 if not near_ch else 15.0
        m.prism('wall', g, 0, top * 0.55, top='trim')
        m.prism('wall', inset(g, 0.2) if inset(g, 0.2).area > 0.2 else g, top * 0.55, top, top='trim')
        c = g.centroid
        spire(c.x, c.y, 0.45, top, top + 2.5, 4, 'trim', rot=ANG + 45)

m.save()
