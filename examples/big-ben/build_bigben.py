"""Elizabeth Tower ("Big Ben"), Westminster, London (Barry & Pugin, 1843-1859).

Evidence
- OSM way/123557148 (height 96, pyramidal roof) and its building:part ways, which give the stages:
    shaft            way/363701224   0 - 51   (~12 m square)
    clock stage      way/363275240   48.5 - 60.5   13.3 m square
    belfry + roof    way/363744574   60.5 - 82, roof height 16.5  -> walls 60.5-65.5, pyramid 65.5-82, 12 m base
    lucarne rows     way/36327708x.. 66.5-67.7 (4 per side), way/3638675xx.. 68.9-70.1 (3 per side)
    lantern + spire  way/363275237   72.5 - 88, roof height 11.5, 6.6 m square
    upper spire      way/1139769319  82 - 91, 3.4 m base; finial to 96 (target height)
- The whole tower is turned about -6.2 deg from north (OSM clock-stage edges).
- Wikimedia Commons photos: shaft in tiers of narrow lancets between vertical ribs, corner buttresses; corbelled
  band under the clock stage; 7 m dials (white, black numerals, gilded square surround) on all 4 sides; corner
  pinnacles; belfry arcade; steep dark iron/slate pyramid with two rows of lucarnes; gilded lantern and spire.
- Colours: honey limestone and dark roof from the photos; Esri imagery (roof #ead4b8 lit stone, dark slopes).
Massing notes: the Palace of Westminster abuts the tower on the S and W at low level; it is not modelled, so those
faces are dressed like the open ones. Ornament (tracery, crests, inscriptions, crockets) is simplified to ribs,
bands, pinnacles and lucarnes.
"""
from tb.api import *

m = Model(__file__, 'Elizabeth Tower (Big Ben)', city='London',
          colors={'wall': '#bba274', 'trim': '#cbb487', 'plinth': '#a99169', 'roof': '#3b4049',
                  'roof_flat': '#8f8a7c', 'frame': '#8a7656', 'glass': '#2f3a46', 'reveal_dark': '#2b2a28',
                  'sill': '#d2bb8f', 'reveal': '#a89068'},
          evidence=[
              {'type': 'osm', 'source': 'OpenStreetMap way/123557148 and 31 building:part ways',
               'used_for': 'outline, rotation, stage heights and widths, lucarne rows, spire'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Big Ben, London (7601809348).jpg',
               'used_for': 'clock stage, belfry, roof lucarnes, pinnacles, stone colour'},
              {'type': 'photo', 'source': 'Wikimedia Commons',
               'title': 'File:London (UK), Elizabeth Tower, -Big Ben- -- 2010 -- 1979.jpg',
               'used_for': 'clock dial surround, corbel band, shaft ribs'},
              {'type': 'photo', 'source': 'Wikimedia Commons',
               'title': 'File:Elizabeth Tower, home of Big Ben - panoramio.jpg',
               'used_for': 'shaft tiers: lancets, string courses, vertical ribs'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Big Ben - panoramio (18).jpg',
               'used_for': 'overall proportions, roof and spire colour'},
              {'type': 'imagery', 'source': 'Esri World Imagery', 'used_for': 'footprint check, roof colour'}],
          limits='The adjoining Palace of Westminster is not modelled, so the S and W faces are shown free-standing. '
                 'Tracery, crockets, shields and the Latin inscription are simplified; lancet count per tier (4) and '
                 'tier heights are read from photos, not drawings. Dial hands are set to 10:08.',
          camera={'hero_azimuth': 215, 'hero_elevation': 18})
lod = m.lod
GOLD = m.color('gold', '#c9a54b')
DIAL = m.color('dial', '#ece6d2')
INK = m.color('ink', '#1c1c1e')

ANG = -6.2                                   # rotation of the tower (OSM clock stage edges)
A = math.radians(ANG)
CX, CY = 0.0, 0.0                            # centre of the clock-stage part = footprint centroid


def W(u, v):
    """local tower coords (u east-ish, v north-ish) -> world."""
    return (CX + u * math.cos(A) - v * math.sin(A), CY + u * math.sin(A) + v * math.cos(A))


def sq(half):
    return rect(CX, CY, 2 * half, 2 * half, angle=ANG)


SIDES = [(0, -1), (1, 0), (0, 1), (-1, 0)]   # S, E, N, W in tower coords


def face(k, half, z0=0.0):
    nu, nv = SIDES[k]
    tu, tv = -nv, nu
    a = W(nu * half - tu * half, nv * half - tv * half)
    b = W(nu * half + tu * half, nv * half + tv * half)
    n = (W(nu, nv)[0] - CX, W(nu, nv)[1] - CY)
    return m.wall(a, b, n, z0=z0)


def frustum(role, h0, z0, h1, z1):
    """Square pyramid / frustum in tower coords."""
    c0 = [W(su * h0, sv * h0) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    c1 = [W(su * h1, sv * h1) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):
        j = (i + 1) % 4
        p0, p1 = (*c0[i], z0), (*c0[j], z0)
        if h1 < 1e-3:
            m.tri(role, p0, p1, (CX, CY, z1))
        else:
            m.quad(role, p0, p1, (*c1[j], z1), (*c1[i], z1))
    if h1 >= 1e-3:
        m.fill(role, sq(h1), z1)


def spike(role, u, v, half, z0, z1, top_role=None, tip=None):
    """Pinnacle: square shaft z0..z1, then a pyramid of height `tip` (default 2.5 x width)."""
    x, y = W(u, v)
    m.box(role, x, y, 2 * half, 2 * half, z0, z1, angle=ANG)
    tip = tip or half * 5
    c = [W(u + su * half * 1.15, v + sv * half * 1.15) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    m.fill(top_role or role, sq_at(u, v, half * 1.15), z1)
    for i in range(4):
        j = (i + 1) % 4
        m.tri(top_role or role, (*c[i], z1), (*c[j], z1), (x, y, z1 + tip))


def sq_at(u, v, half):
    x, y = W(u, v)
    return rect(x, y, 2 * half, 2 * half, angle=ANG)


def disc(F, role, sc, hc, r, d, n=32, r_in=0.0):
    """A flat disc (or ring) on a face, standing at depth d."""
    for k in range(n):
        t0, t1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p0 = (sc + r * math.cos(t0), hc + r * math.sin(t0), d)
        p1 = (sc + r * math.cos(t1), hc + r * math.sin(t1), d)
        if r_in <= 0:
            F.t3(role, (sc, hc, d), p0, p1)
        else:
            F.q(role, (sc + r_in * math.cos(t0), hc + r_in * math.sin(t0), d), p0, p1,
                (sc + r_in * math.cos(t1), hc + r_in * math.sin(t1), d))


def bar(F, role, sc, hc, ang, r0, r1, w, d):
    """A thin bar from radius r0 to r1 at angle ang (clock hands, numerals)."""
    ca, sa = math.cos(ang), math.sin(ang)
    px, py = -sa * w / 2, ca * w / 2
    a0, a1 = (sc + ca * r0, hc + sa * r0), (sc + ca * r1, hc + sa * r1)
    F.q(role, (a0[0] + px, a0[1] + py, d), (a0[0] - px, a0[1] - py, d),
        (a1[0] - px, a1[1] - py, d), (a1[0] + px, a1[1] + py, d))


# ---- heights (OSM building:part ways) -------------------------------------------------------------------------
PLINTH = 7.0          # way/1134629402 (7 m base)
SHAFT_TOP = 46.0      # shaft body, then corbels to the clock stage
CLOCK0, CLOCK1 = 48.5, 60.5
BELFRY1 = 65.5        # walls of way/363744574 (60.5 + 21.5 - 16.5)
ROOF_APEX = 82.0
LANTERN0, LANTERN1 = 72.5, 76.5   # way/363275237 walls (88 - 11.5 roof)
SPIRE_KINK, SPIRE_TOP, FINIAL = 82.0, 91.0, 96.0

H_SHAFT = 6.0         # 12 m shaft
H_CLOCK = 6.64        # 13.28 m clock stage
H_BELFRY = 6.0        # 12 m (way/363744574)
H_LANTERN = 3.3       # 6.6 m (way/363275237)

# ---- 1. plinth -------------------------------------------------------------------------------------------------
H_PL = 6.45
m.prism('plinth', sq(H_PL), 0, PLINTH, top='trim')
for k in range(4):
    F = face(k, H_PL)
    L = F.L
    for c in bays(1.2, L - 1.2, 0, 4):                            # blind pointed panels
        F.slab('wall', c - 0.7, c + 0.7, 1.2, 5.2, 0.05, top=True)
    band(F, 0, L, PLINTH, height=0.5, proj=0.18, ends=(1, 1))
    band(F, 0, L, 0.6, height=0.6, proj=0.12, ends=(1, 1), role='plinth')

# ---- 2. the shaft: tiers of lancets between ribs, corner buttresses ------------------------------------------------
TIERS = [PLINTH, 14.8, 22.6, 30.4, 38.2, SHAFT_TOP]
for k in range(4):
    F = face(k, H_SHAFT)
    L = F.L
    holes = []
    cs = bays(0.9, L - 0.9, 0, 4)
    for t0, t1 in zip(TIERS, TIERS[1:]):
        for c in cs:
            holes.append(window(F, c, t0 + 1.2, w=0.62, h=t1 - t0 - 2.3, arched=True, sill=True, mullion=False,
                                transom=False, depth=0.3, lod=lod))
    wall_with_holes(F, 0, L, PLINTH, SHAFT_TOP, holes)
    F.rect('wall', 0, L, 0, PLINTH)                               # hidden behind the plinth, closes the box
    # corner buttresses
    F.slab('wall', -0.35, 0.9, PLINTH, SHAFT_TOP + 1.0, 0.35, top=True)
    F.slab('wall', L - 0.9, L + 0.35, PLINTH, SHAFT_TOP + 1.0, 0.35, top=True)
    # vertical ribs between the lancet axes and between pairs of ribs
    step = cs[1] - cs[0]
    ribs = [c + step / 2 for c in cs[:-1]] + [cs[0] - step / 2 + 0.25, cs[-1] + step / 2 - 0.25]
    if lod >= 1:
        ribs += [c - 0.62 for c in cs] + [c + 0.62 for c in cs]
    for r in ribs:
        wdt = 0.24 if lod >= 1 else 0.3
        F.slab('trim', r - wdt / 2, r + wdt / 2, PLINTH, SHAFT_TOP, 0.12, sides=(True, True), top=True)
    # string courses and the panel frieze under each
    for z in TIERS[1:-1]:
        band(F, 0.9, L - 0.9, z, height=0.35, proj=0.2, role='trim')
        F.slab('wall', 0.9, L - 0.9, z - 1.25, z - 0.35, 0.06, sides=(False, False))
        if lod >= 2:
            for c in bays(1.3, L - 1.3, 0, 12):                   # quatrefoil panel row, as small gilded dots
                F.slab('trim', c - 0.16, c + 0.16, z - 0.95, z - 0.63, 0.12, top=True)
m.fill('roof_flat', sq(H_SHAFT), SHAFT_TOP)

# ---- 3. corbelled band up to the clock stage ----------------------------------------------------------------------
z = SHAFT_TOP
for half, hgt in ((6.2, 0.8), (6.42, 0.8), (6.64, 0.9)):
    m.prism('trim', sq(half), z, z + hgt, top='trim')
    if lod >= 1:
        for k in range(4):
            F = face(k, half)
            for c in bays(0.3, F.L - 0.3, 0, 14):
                F.slab('wall', c - 0.12, c + 0.12, z + 0.05, z + hgt - 0.05, 0.08)
    z += hgt

# ---- 4. clock stage with the four dials -----------------------------------------------------------------------------
for k in range(4):
    F = face(k, H_CLOCK)
    L = F.L
    F.rect('wall', 0, L, CLOCK0, CLOCK1)
    sc, hc, R = L / 2, 54.6, 3.5                                  # 7 m dials
    # gilded square surround, dark backing, the dial
    F.slab(GOLD, sc - 4.25, sc + 4.25, hc - 4.25, hc + 4.25, 0.08, top=True, bottom=True)
    for (s0, s1, h0, h1) in ((sc - 4.25, sc + 4.25, hc + 3.8, hc + 4.25), (sc - 4.25, sc + 4.25, hc - 4.25, hc - 3.8),
                             (sc - 4.25, sc - 3.8, hc - 4.25, hc + 4.25), (sc + 3.8, sc + 4.25, hc - 4.25, hc + 4.25)):
        F.slab(GOLD, s0, s1, h0, h1, 0.18, d0=-0.08, top=True, bottom=True)
    disc(F, INK, sc, hc, R + 0.18, -0.1, n=32 if lod >= 1 else 20)
    disc(F, DIAL, sc, hc, R - 0.05, -0.12, n=32 if lod >= 1 else 20)
    for j in range(12):                                           # numerals as bars, minute ring
        a = math.pi / 2 - j * math.pi / 6
        bar(F, INK, sc, hc, a, R - 0.85, R - 0.3, 0.32 if j % 3 == 0 else 0.2, -0.14)
    if lod >= 1:
        disc(F, INK, sc, hc, R - 0.18, -0.13, n=32, r_in=R - 0.26)
    # hands at 10:08
    bar(F, INK, sc, hc, math.pi / 2 - (10 + 8 / 60) * math.pi / 6, -0.4, 2.1, 0.28, -0.16)
    bar(F, INK, sc, hc, math.pi / 2 - 8 * math.pi / 30, -0.5, 3.0, 0.18, -0.18)
    disc(F, GOLD, sc, hc, 0.22, -0.19, n=8)
    # corner piers, band of small arches over the dial (gilded inscription band), cornice
    F.slab('trim', -0.3, 0.75, CLOCK0, CLOCK1, 0.3, top=True)
    F.slab('trim', L - 0.75, L + 0.3, CLOCK0, CLOCK1, 0.3, top=True)
    band(F, 0.75, L - 0.75, hc - 4.6, height=0.35, proj=0.15)
    F.slab(GOLD, 0.75, L - 0.75, 59.2, 59.6, 0.1, sides=(False, False), top=True)
    if lod >= 1:
        for c in bays(1.1, L - 1.1, 0, 10):
            F.slab('trim', c - 0.12, c + 0.12, 59.65, 60.2, 0.12, top=True)
    cornice(F, -0.3, L + 0.3, CLOCK1, depth=0.45, kind='simple', ends=(1, 1), lod=lod)
m.fill('roof_flat', sq(H_CLOCK), CLOCK1)

# parapet round the clock-stage top, with corner pinnacles
ring_ = subtract(sq(H_CLOCK + 0.1), sq(H_CLOCK - 0.25))
m.prism('trim', ring_, CLOCK1, CLOCK1 + 0.9, top='trim')
for su in (-1, 1):
    for sv in (-1, 1):
        spike('trim', su * (H_CLOCK - 0.2), sv * (H_CLOCK - 0.2), 0.5, CLOCK1, CLOCK1 + 3.4, top_role=GOLD, tip=3.0)

# ---- 5. belfry: arcade of openings under the roof -----------------------------------------------------------------
for k in range(4):
    F = face(k, H_BELFRY)
    L = F.L
    F.rect('wall', 0, L, CLOCK1, CLOCK1 + 1.0)
    arch_row(F, 0.4, L - 0.4, CLOCK1 + 1.0, 3.0, count=7, pier=0.5, depth=0.8, back='reveal_dark', lod=lod)
    F.rect('wall', 0, L, CLOCK1 + 4.0 + 0, BELFRY1)
    band(F, 0, L, CLOCK1 + 1.0, height=0.25, proj=0.12, ends=(1, 1))
    cornice(F, 0, L, BELFRY1, depth=0.5, kind='simple', ends=(1, 1), lod=lod)
    F.slab(GOLD, 0, L, BELFRY1 - 0.55, BELFRY1 - 0.35, 0.3, sides=(False, False), top=True, bottom=True)

# ---- 6. the steep pyramid roof with two rows of lucarnes ----------------------------------------------------------
frustum('roof', H_BELFRY, BELFRY1, H_BELFRY * (ROOF_APEX - LANTERN0) / (ROOF_APEX - BELFRY1), LANTERN0)


def r_at(zz):
    return H_BELFRY * (ROOF_APEX - zz) / (ROOF_APEX - BELFRY1)


def lucarne(k, s_off, zb, w=1.3, hw=0.9, hg=0.7):
    """A small gabled dormer on side k, centred s_off along the side, sill at zb."""
    nu, nv = SIDES[k]
    tu, tv = -nv, nu
    r = r_at(zb) + 0.25
    back = r - 1.6
    P = lambda s, d, zz: (*W(nu * d + tu * s, nv * d + tv * s), zz)
    s0, s1 = s_off - w / 2, s_off + w / 2
    # front with a dark opening
    m.quad('roof', P(s0, r, zb), P(s1, r, zb), P(s1, r, zb + 0.15), P(s0, r, zb + 0.15))
    m.quad('reveal_dark', P(s0 + 0.25, r, zb + 0.15), P(s1 - 0.25, r, zb + 0.15),
           P(s1 - 0.25, r, zb + hw), P(s0 + 0.25, r, zb + hw))
    m.quad('roof', P(s0, r, zb + 0.15), P(s0 + 0.25, r, zb + 0.15), P(s0 + 0.25, r, zb + hw), P(s0, r, zb + hw))
    m.quad('roof', P(s1 - 0.25, r, zb + 0.15), P(s1, r, zb + 0.15), P(s1, r, zb + hw), P(s1 - 0.25, r, zb + hw))
    m.tri(GOLD, P(s0, r, zb + hw), P(s1, r, zb + hw), P(s_off, r, zb + hw + hg))
    # cheeks and roof
    m.quad('roof', P(s0, back, zb), P(s0, r, zb), P(s0, r, zb + hw), P(s0, back, zb + hw))
    m.quad('roof', P(s1, r, zb), P(s1, back, zb), P(s1, back, zb + hw), P(s1, r, zb + hw))
    m.quad('roof', P(s0, back, zb + hw), P(s0, r, zb + hw), P(s_off, r, zb + hw + hg), P(s_off, back, zb + hw + hg))
    m.quad('roof', P(s1, r, zb + hw), P(s1, back, zb + hw), P(s_off, back, zb + hw + hg), P(s_off, r, zb + hw + hg))
    if lod >= 1:                                                  # gilded finial
        x, y = W(nu * r + tu * s_off, nv * r + tv * s_off)
        m.box(GOLD, x, y, 0.12, 0.12, zb + hw + hg - 0.1, zb + hw + hg + 0.6, angle=ANG)


for k in range(4):
    for s in (-3.1, -1.05, 1.05, 3.1):                            # OSM ridges at 66.5-67.7
        lucarne(k, s, 66.3)
    for s in (-2.25, 0.0, 2.25):                                  # OSM ridges at 68.9-70.1
        lucarne(k, s, 68.8, w=1.2, hw=0.8, hg=0.65)
    # gilded hip ribs: a thin strip up each corner of the roof
nu_corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
for su, sv in nu_corners:                                         # gilded corner pinnacles on the belfry
    spike(GOLD, su * (H_BELFRY - 0.15), sv * (H_BELFRY - 0.15), 0.25, BELFRY1, BELFRY1 + 1.6, tip=2.0)

# ---- 7. lantern (Ayrton light) and spire ---------------------------------------------------------------------------
for k in range(4):
    F = face(k, H_LANTERN)
    L = F.L
    holes = [window(F, c, LANTERN0 + 0.6, w=1.0, h=2.0, arched=True, sill=False, mullion=False, transom=False,
                    depth=0.25, lod=lod) for c in bays(0.6, L - 0.6, 0, 3)]
    wall_with_holes(F, 0, L, LANTERN0, LANTERN1, holes, role='roof')
    F.slab(GOLD, -0.15, 0.4, LANTERN0, LANTERN1, 0.15, top=True)
    F.slab(GOLD, L - 0.4, L + 0.15, LANTERN0, LANTERN1, 0.15, top=True)
    cornice(F, -0.15, L + 0.15, LANTERN1, depth=0.35, kind='simple', ends=(1, 1), lod=lod)
m.fill('roof_flat', sq(H_LANTERN), LANTERN0)
for su, sv in nu_corners:
    spike(GOLD, su * (H_LANTERN + 0.05), sv * (H_LANTERN + 0.05), 0.2, LANTERN1, LANTERN1 + 1.2, tip=1.6)

h_kink = H_LANTERN * (88.0 - SPIRE_KINK) / (88.0 - LANTERN1)      # way/363275237 roof slope at 82 m (~1.7)
frustum('roof', H_LANTERN, LANTERN1, h_kink, SPIRE_KINK)
m.prism(GOLD, subtract(sq(h_kink + 0.12), sq(h_kink - 0.1)), SPIRE_KINK - 0.4, SPIRE_KINK + 0.1)
frustum('roof', h_kink, SPIRE_KINK, 0.0, SPIRE_TOP)

# finial: gilded stem, orb and cross-fleury to 96 m (OSM height)
m.cylinder(GOLD, CX, CY, 0.18, SPIRE_TOP - 0.6, FINIAL - 0.8, sides=6)
m.lathe(GOLD, CX, CY, 92.6, 93.6, 0.45, [(0, 0.2), (0.3, 1.0), (0.7, 1.0), (1, 0.2)], sides=8)
x0, y0 = W(0, 0)
m.box(GOLD, x0, y0, 1.4, 0.16, FINIAL - 1.6, FINIAL - 1.3, angle=ANG)
m.box(GOLD, x0, y0, 0.16, 1.4, FINIAL - 1.6, FINIAL - 1.3, angle=ANG)
m.box(GOLD, x0, y0, 0.2, 0.2, FINIAL - 0.8, FINIAL, angle=ANG)

m.save()
