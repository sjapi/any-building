"""Taj Mahal, Agra (1632-1653). Evidence: OSM way/375257537 (plinth outline) + its building:parts
(way/375377794 mausoleum octagon h30, way/383059882 main dome h60 roof:height 19, relation/5699258 chhatri,
way/3752638xx/3752684xx/3753527xx minaret chhatris h36.5-41, relation/558505x minaret balconies at 14/21/32 m),
Wikimedia Commons photos from the south axis (File:Taj Mahal India.jpg, File:TajMehel.jpg), Esri imagery (layout,
marble colour).

Massing notes
- plinth: OSM outline (95 m square + minaret bastions + south stair), 6.5 m (OSM 5, published ~6.7), blind arcade
- mausoleum: chamfered square 56.2 m (OSM octagon), centred (-1.0, 1.8); parapet 33 m above ground
  (photo ratio vs. 73 m total), pishtaq frame rises to 35 m with guldasta pinnacles
- each main face: central pishtaq with one deep iwan, two stacked arched niches either side; chamfers: 2 stacked niches
- drum r 12 m 33->41 m; onion dome r 13.5 m (photo: dome width ~0.47 x facade width) 41->66 m; gold finial to 73 m
- four chhatris at (+-18, +-18) from the centre (OSM relation/5699258), 8 columns, small onion dome
- four minarets at the OSM positions, tapering, 3 balconies, open chhatri top; ~49 m (photos; OSM tags 41 m look low)
- colours: white Makrana marble (photos), black inlay calligraphy frames, gilded finials
- unknown / simplified: pointed arches drawn round, no pietra dura, minaret outward lean omitted
"""
from tb.api import *

m = Model(__file__, 'Taj Mahal', city='Agra',
          colors={'wall': '#f2eee6', 'trim': '#e7e0d2', 'roof': '#f5f2ec', 'roof_flat': '#e6dfd2',
                  'plinth': '#ece6da', 'reveal': '#d9d2c5', 'reveal_dark': '#4a4540', 'glass': '#3e3a36',
                  'frame': '#cfc6b6', 'sill': '#e7e0d2', 'parapet': '#efeae1'},
          evidence=[
              {'type': 'osm', 'source': 'OpenStreetMap way/375257537 and its building:part ways/relations',
               'used_for': 'plinth outline, mausoleum octagon, dome, chhatri and minaret positions and heights'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Taj Mahal India.jpg',
               'used_for': 'south front: pishtaq, stacked niches, dome / drum / chhatri proportions, minarets'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:TajMehel.jpg',
               'used_for': 'height ratios parapet / dome / finial, minaret balconies'},
              {'type': 'imagery', 'source': 'Esri World Imagery', 'used_for': 'layout on the plinth, marble colour'}],
          limits='Mughal pointed arches are drawn as round arches; pietra dura inlay, calligraphy and jali screens '
                 'are reduced to dark frame lines and dark panels; the slight outward lean of the minarets is '
                 'omitted. The mosque, jawab, gardens and the red-sandstone terrace are not part of this model. '
                 'Plinth height and parapet height are estimated from photos and published figures.',
          camera={'hero_azimuth': 200, 'hero_elevation': 18})
lod = m.lod
inlay = m.color('inlay', '#4f4943')
gold = m.color('gold', '#c9a64a')
niche_back = m.color('niche_back', '#ddd6ca')

P = 6.5            # plinth top
PARAPET = 33.0     # mausoleum wall top
PISH = 35.0        # pishtaq top
CX, CY = -1.0, 1.8 # mausoleum centre (OSM way/375377794)
H, CH = 28.1, 7.3  # half width, chamfer (OSM octagon)


def box_on(F, s0, s1, h0, h1, d):
    """Closed block standing on the wall plane, d metres thick into the wall (for parts above the roof)."""
    poly = Polygon([F.at(s0, 0), F.at(s1, 0), F.at(s1, d), F.at(s0, d)])
    if not poly.exterior.is_ccw:
        poly = Polygon(list(poly.exterior.coords)[::-1])
    m.prism('wall', poly, F.z0 + h0, F.z0 + h1, top='trim')


def niche(F, s, w, z0, top, depth, holes, dark=True):
    """Arched recess (iwan) with a shaded back and a dark opening in it; returns nothing, adds the hole."""
    spring = top - w / 2
    hole = (s - w / 2, s + w / 2, z0, spring, True)
    holes.append(hole)
    reveal(F, hole, depth, m='reveal')
    glazing(F, hole, depth, frame='niche_back', glass='niche_back', mull=False, transom=False)
    if dark:                                    # door / jali panel at the back of the recess
        dw = w * 0.42
        F.rect('reveal_dark', s - dw / 2, s + dw / 2, z0, z0 + (spring - z0) * 0.75, depth - 0.03)
    # thin inlay line framing the arch
    if lod >= 1:
        t = 0.18
        F.rect('inlay', s - w / 2 - 0.5, s - w / 2 - 0.5 + t, z0, top + 0.4, -0.02)
        F.rect('inlay', s + w / 2 + 0.5 - t, s + w / 2 + 0.5, z0, top + 0.4, -0.02)
        F.rect('inlay', s - w / 2 - 0.5, s + w / 2 + 0.5, top + 0.4, top + 0.4 + t, -0.02)


def pinnacle(x, y, z, h, r=0.55):
    """Guldasta: slender shaft with a tiny bud dome."""
    sides = 8 if lod >= 1 else 6
    m.cylinder('trim', x, y, r, z, z + h, sides=sides)
    m.lathe('roof', x, y, z + h, z + h + 1.4, r * 1.3,
            [(0, 0.8), (0.3, 1.0), (0.7, 0.5), (1, 0)], sides=sides)


# --- 1. plinth: OSM outline with a blind arcade on the long sides ----------------------------------------------
fp = m.footprint('osm')
for e in m.edges(fp):
    F = m.wall(e['a'], e['b'], e['n'])
    L = e['len']
    if L > 20:
        n = max(1, round(L / 4.2))
        F.rect('plinth', 0, L, 0, 0.6)
        arch_row(F, 0, L, 0.6, 5.0, count=n, pier=1.1, depth=0.45, back='reveal', role='plinth',
                 archivolt=False, lod=lod)
        F.rect('plinth', 0, L, 5.6, P)
    else:
        F.rect('plinth', 0, L, 0, P)
    band(F, 0, L, P, height=0.35, proj=0.15, role='trim', ends=m.corners(fp)[e['i']])
m.fill('roof_flat', fp, P)

# --- 2. the mausoleum: chamfered square --------------------------------------------------------------------------
oct_ = ring([(CX + H - CH, CY - H), (CX + H, CY - H + CH), (CX + H, CY + H - CH), (CX + H - CH, CY + H),
             (CX - H + CH, CY + H), (CX - H, CY + H - CH), (CX - H, CY - H + CH), (CX - H + CH, CY - H)])
HW = PARAPET - P                               # wall height above the plinth
for e in m.edges(oct_):
    F = m.wall(e['a'], e['b'], e['n'], z0=P)
    L = e['len']
    holes = []
    if L > 20:                                 # main face: pishtaq + two stacked niches each side
        c = L / 2
        pw = 22.0                              # pishtaq width (photo: ~40 % of the full front)
        niche(F, c, 11.0, 0.4, HW - 3.2, 3.5, holes)
        side = (L - pw) / 2
        for sc in (side / 2, L - side / 2):
            w = min(5.2, side - 2.0)
            niche(F, sc, w, 0.6, HW / 2 - 0.8, 1.4, holes)
            niche(F, sc, w, HW / 2 + 0.6, HW - 1.4, 1.4, holes)
        wall_with_holes(F, 0, L, 0, HW, holes)
        # pishtaq frame standing slightly proud, rising above the parapet
        F.slab('wall', c - pw / 2, c - pw / 2 + 0.9, 0, HW, 0.35, top=False)
        F.slab('wall', c + pw / 2 - 0.9, c + pw / 2, 0, HW, 0.35, top=False)
        box_on(F, c - pw / 2, c + pw / 2, HW, PISH - P, 1.0)
        F.rect('inlay', c - pw / 2 + 1.3, c + pw / 2 - 1.3, HW - 1.4, HW - 1.1, -0.02)   # calligraphy band
        for s in (c - pw / 2 + 0.45, c + pw / 2 - 0.45):
            x, y = F.at(s, 0.3)
            pinnacle(x, y, PISH, 3.2)
    else:                                      # chamfer: two stacked niches
        w = L - 3.2
        niche(F, L / 2, w, 0.6, HW / 2 - 0.8, 1.4, holes)
        niche(F, L / 2, w, HW / 2 + 0.6, HW - 1.4, 1.4, holes)
        wall_with_holes(F, 0, L, 0, HW, holes)
    band(F, 0, L, HW - 0.6, height=0.4, proj=0.18, ends=m.corners(oct_)[e['i']])
    F.slab('plinth', 0, L, 0, 0.35, 0.12, sides=(False, False), top=True)
m.roof_flat(oct_, PARAPET, parapet=1.0, parapet_w=0.35)
for x, y in list(oct_.exterior.coords)[:-1]:   # guldastas on the chamfer corners
    pinnacle(x, y, PARAPET, 4.0, r=0.6)

# --- 3. drum, main onion dome and finial (OSM way/383059882 + photos) ------------------------------------------
DS = 32 if lod >= 2 else (24 if lod == 1 else 16)
DRUM_R, DOME_R = 12.0, 14.0
m.cylinder('wall', CX, CY, DRUM_R + 0.6, PARAPET, PARAPET + 1.0, sides=DS)          # drum base step
m.cylinder('wall', CX, CY, DRUM_R, PARAPET + 1.0, 41.0, sides=DS)
m.cylinder('trim', CX, CY, DRUM_R + 0.35, 39.6, 40.2, sides=DS)                       # moulding band
m.cylinder('inlay', CX, CY, DRUM_R + 0.02, 37.2, 37.6, sides=DS)                      # inlay band
m.lathe('roof', CX, CY, 41.0, 66.0, DOME_R,
        [(0, 0.84), (0.05, 0.92), (0.14, 0.99), (0.28, 1.03), (0.42, 1.02), (0.55, 0.95), (0.66, 0.83),
         (0.76, 0.64), (0.84, 0.43), (0.9, 0.25), (0.95, 0.11), (1, 0)], sides=DS)
m.lathe('roof', CX, CY, 64.6, 66.6, 2.4, [(0, 1), (0.5, 0.8), (1, 0)], sides=12)      # lotus cap
m.lathe('gold', CX, CY, 66.4, 73.5, 0.9,
        [(0, 0.35), (0.12, 1.0), (0.24, 0.35), (0.36, 0.9), (0.48, 0.3), (0.62, 0.75), (0.74, 0.25),
         (0.86, 0.18), (1, 0)], sides=8)

# --- 4. the four chhatris around the dome (OSM relation/5699258: offset 18 m) ------------------------------------
cols = 8
for sx in (-1, 1):
    for sy in (-1, 1):
        x, y = CX + 18.0 * sx, CY + 18.0 * sy
        m.cylinder('wall', x, y, 5.5, PARAPET, PARAPET + 1.2, sides=8)
        for k in range(cols):
            a = 2 * math.pi * (k + 0.5) / cols
            m.cylinder('trim', x + 4.6 * math.cos(a), y + 4.6 * math.sin(a), 0.38, PARAPET + 1.2, 38.0, sides=6)
        m.cylinder('reveal', x, y, 2.6, PARAPET + 1.2, 38.0, sides=8)                 # shaded inner core
        m.cylinder('trim', x, y, 5.9, 38.0, 38.4, sides=8)                             # chajja eave
        m.cylinder('wall', x, y, 4.6, 38.4, 39.6, sides=16)
        m.lathe('roof', x, y, 39.6, 44.6, 4.6,
                [(0, 0.92), (0.2, 1.0), (0.4, 0.95), (0.6, 0.72), (0.8, 0.38), (1, 0)], sides=16)
        m.lathe('gold', x, y, 44.4, 46.2, 0.35, [(0, 1), (0.3, 1.4), (0.6, 0.6), (1, 0)], sides=6)

# --- 5. the four minarets (OSM chhatri rings for positions; balconies relation/558505x) --------------------------
minarets = []
for ref in ('osm:way/375263821', 'osm:way/375268420', 'osm:way/375352705', 'osm:way/375352706'):
    c = m.footprint(ref).centroid
    minarets.append((c.x, c.y))
MS = 16 if lod >= 2 else 10
# photos: minaret chhatri finials stand level with the dome's widest part -> ~40 m above the plinth
M_TOP = P + 33.5                               # shaft top / last balcony
BALC = [P + 11.5, P + 22.5, M_TOP]             # three balconies, evenly spaced (photos)
for x, y in minarets:
    m.cylinder('plinth', x, y, 3.3, P, P + 1.2, sides=8)                              # octagonal base
    m.lathe('wall', x, y, P + 1.2, M_TOP, 2.7, [(0, 1.0), (1, 0.8)], sides=MS)          # tapering shaft
    for zb in BALC:
        rs = 2.7 * (1 - 0.2 * (zb - P - 1.2) / (M_TOP - P - 1.2))
        m.lathe('trim', x, y, zb - 1.2, zb, rs, [(0, 1.0), (1, 1.4)], sides=MS)         # corbel cone
        m.cylinder('trim', x, y, rs * 1.4, zb, zb + 0.8, sides=MS)                     # balcony parapet
        m.cylinder('inlay', x, y, rs + 0.02, zb - 2.0, zb - 1.75, sides=MS)
    # open chhatri on top
    z = M_TOP + 0.8
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        m.cylinder('trim', x + 1.8 * math.cos(a), y + 1.8 * math.sin(a), 0.2, z, z + 3.0, sides=6)
    m.cylinder('reveal', x, y, 1.1, z, z + 3.0, sides=8)
    m.cylinder('trim', x, y, 2.5, z + 3.0, z + 3.35, sides=8)
    m.lathe('roof', x, y, z + 3.35, z + 7.2, 2.1, [(0, 0.92), (0.25, 1.0), (0.5, 0.85), (0.75, 0.45), (1, 0)],
            sides=12)
    m.lathe('gold', x, y, z + 7.0, z + 8.6, 0.22, [(0, 1), (0.3, 1.4), (0.6, 0.6), (1, 0)], sides=6)

m.save()
