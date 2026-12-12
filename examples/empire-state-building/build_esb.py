"""Empire State Building, New York (Shreve, Lamb & Harmon, 1931).

Evidence: OSM way/34633854 + 10 building:part ways (setback tiers, mast, antenna, heights in OSM tags);
Wikimedia Commons photos (from Rockefeller Center, Madison Square 2014, street view Aug 2021);
Esri World Imagery (setback layout, roof colour).

Massing notes
- Lot 129.5 x 59.5 m, long sides on W 33rd / W 34th St, short front on 5th Avenue (SE).
- Tiers from OSM parts (min_height-height): podium 0-17 (OSM leaves a 17-20 gap; tower tier is
  extended down to 17), 17-75, 75-90, 90-115, main shaft 115-255, 255-290, 290-310, 310-320,
  observatory 320-330, mooring mast (octagon r~6.7) 330-390, antenna to 443.2.
- Walls: Indiana limestone piers with continuous recessed window strips (windows + aluminium
  spandrels read as one grey stripe from a distance) - modelled as vertical slots, no per-floor panes.
- Podium: shop windows at street level, recessed 5th Avenue entrance.
- Colours from photos: light beige-grey limestone, grey strips, silver mast; roofs from satellite.
- Unknown / simplified: per-floor spandrels, art-deco crown fins and lighting, the NW (back) wall
  is dressed like the others.
"""
from tb.api import *

m = Model(__file__, 'Empire State Building', city='New York',
          colors={'wall': '#d4cdbd', 'trim': '#ddd6c6', 'roof_flat': '#8d8378', 'glass': '#66717b',
                  'reveal': '#a39d91', 'frame': '#c9ccd0', 'shop_glass': '#3e4a52', 'reveal_dark': '#2f3438'},
          evidence=[
              {'type': 'photo', 'source': 'Wikimedia Commons',
               'title': 'File:Empire State Building from Rockefeller Center.jpg',
               'used_for': 'setback silhouette, mast proportions'},
              {'type': 'photo', 'source': 'Wikimedia Commons',
               'title': 'File:Empire State Building from Madison Square New York City, May 2014 - 023.jpg',
               'used_for': 'pier / window-strip rhythm, wall and mast colours, crown'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Empire State Building August 2021.jpg',
               'used_for': 'mast and antenna stages'},
              {'type': 'imagery', 'source': 'Esri World Imagery', 'used_for': 'setback layout, roof colour'}],
          limits='Window strips are continuous slots (no per-floor spandrels); crown ornament, lighting and '
                 'antenna equipment simplified; heights follow OSM tags; the NW wall is dressed like the street sides.')
mast = m.color('mast', '#c6cacf')
mast_dark = m.color('mast_dark', '#8f959b')

PITCH = {2: 1.9, 1: 2.6, 0: 4.0}[m.lod]


def slots(F, z0, z1, pitch, w, bottom_gap=1.0, top_gap=1.4, margin=1.4, depth=0.3, extra=()):
    """Limestone wall with continuous recessed window strips (Empire State facade rhythm)."""
    L = F.L
    holes = list(extra)
    n = int((L - 2 * margin) // pitch) if L > 2 * margin + w else 0
    if n >= 1:
        span = n * pitch
        start = (L - span) / 2 + pitch / 2
        for k in range(n):
            c = start + k * pitch
            h = (c - w / 2, c + w / 2, z0 + bottom_gap, z1 - top_gap, False)
            if any(not (h[1] < e[0] - 0.3 or h[0] > e[1] + 0.3) and h[2] < e[3] for e in extra):
                # strip starts above an extra opening (e.g. entrance) with a pier of stone between
                top_extra = max(e[3] for e in extra if not (h[1] < e[0] - 0.3 or h[0] > e[1] + 0.3))
                h = (h[0], h[1], top_extra + 1.5, h[3], False)
                if h[3] - h[2] < 2:
                    continue
            holes.append(h)
            reveal(F, h, depth, sill=True)
            F.rect('glass', h[0], h[1], h[2], h[3], depth)
    wall_with_holes(F, 0, L, z0, z1, holes)
    return holes


def tier(poly, z0, z1, pitch=PITCH, w=0.9, parapet=1.0, band_h=0.7):
    corners = m.corners(poly)
    for e in m.edges(poly):
        F = m.wall(e['a'], e['b'], e['n'])
        if e['len'] < 3.0:
            F.rect('wall', 0, F.L, z0, z1)
        else:
            slots(F, z0, z1, pitch, w)
        band(F, 0, F.L, z1 + parapet, height=band_h, proj=0.15, ends=corners[e['i']])
    roof_with_parapet(poly, z1, parapet)


def roof_with_parapet(poly, z, h, w=0.35):
    """Flat roof with a stone parapet (outer face continues the wall; inner face looks onto the roof)."""
    m.fill('roof_flat', poly, z)
    inner = inset(poly, w)
    for e in m.edges(poly):
        m.wall(e['a'], e['b'], e['n']).rect('wall', 0, e['len'], z, z + h)
    for e in m.edges(inner):
        m.wall(e['b'], e['a'], (-e['n'][0], -e['n'][1])).rect('parapet', 0, e['len'], z, z + h)
    m.fill('roof_trim', subtract(poly, inner), z + h)


# --- footprints (OSM building:part ways)
lot = m.footprint('osm')                              # 0-17 podium (relation/10872054 outer ring)
t75 = m.footprint('osm:way/137425131')                # 20-75
t90 = m.footprint('osm:way/137425133')                # 75-90
t115 = m.footprint('osm:way/137425128')               # 90-115
t255 = m.footprint('osm:way/137425127')               # 115-255 main shaft
t290 = m.footprint('osm:way/137425129')               # 255-290
t310 = m.footprint('osm:way/137425125')               # 290-310
t320 = m.footprint('osm:way/137425144')               # core to 320
t330 = m.footprint('osm:way/137425142')               # core to 330 (86th-floor observatory)

# --- podium 0-17: shops at street level, recessed entrance on 5th Avenue, slots above
Z_POD = 17.0
corners = m.corners(lot)
for e in m.edges(lot):
    F = m.wall(e['a'], e['b'], e['n'])
    L = F.L
    extra = []
    if e['street'] == '5th Avenue':
        # main entrance: tall recessed portal in the middle of the 5th Avenue front
        ent = (L / 2 - 4.5, L / 2 + 4.5, 0.0, 10.5, False)
        reveal(F, ent, 2.4, m='reveal', sill=False)
        F.rect('reveal_dark', ent[0], ent[1], ent[2], ent[3], 2.4)
        F.slab('trim', ent[0] - 0.8, ent[1] + 0.8, ent[3], ent[3] + 1.0, 0.3, top=True, bottom=True)
        extra.append(ent)
    # shop windows along the ground floor
    sp = 5.0 if m.lod >= 1 else 8.0
    n = int((L - 4) // sp)
    st = (L - n * sp) / 2 + sp / 2
    for k in range(n):
        c = st + k * sp
        if any(c + 1.7 > x[0] - 0.8 and c - 1.7 < x[1] + 0.8 for x in extra):
            continue
        h = (c - 1.6, c + 1.6, 0.5, 4.4, False)
        reveal(F, h, 0.35, m='shop_frame', sill=True)
        F.rect('shop_glass', h[0], h[1], h[2], h[3], 0.35)
        extra.append(h)
    holes = slots(F, 0, Z_POD, PITCH * 1.25, 1.0, bottom_gap=5.6, top_gap=1.2, extra=extra)
    band(F, 0, L, 5.0, height=0.5, proj=0.2, ends=corners[e['i']])
    band(F, 0, L, Z_POD + 0.8, height=0.6, proj=0.2, ends=corners[e['i']])
roof_with_parapet(lot, Z_POD, 0.8)

# --- setback tiers
tier(t75, Z_POD, 75.0)
tier(t90, 75.0, 90.0)
tier(t115, 90.0, 115.0)
tier(t255, 115.0, 255.0)
tier(t290, 255.0, 290.0)
tier(t310, 290.0, 310.0, w=0.8)
tier(t320, 310.0, 320.0, w=0.8, parapet=0.6)
tier(t330, 320.0, 330.0, pitch=PITCH * 1.4, w=1.2, parapet=1.2)   # observatory level

# --- mooring mast and antenna (OSM way/265932618 octagon r~6.7 to 390, way/137425145 r~4.4 to 443.2)
cx, cy = (-1.1, -2.45)
sides = 8
m.lathe(mast, cx, cy, 331.2, 382.0, 6.6,
        [(0.0, 1.0), (0.45, 0.93), (0.46, 0.86), (0.75, 0.80), (0.76, 0.70), (0.92, 0.62), (0.93, 0.50), (1.0, 0.42)],
        sides=sides)
# aluminium fins on the mast shaft (4 diagonals)
if m.lod >= 1:
    for k in range(4):
        a = math.radians(45 + 90 * k + 22.5)
        r = 6.4
        m.box(mast, cx + r * math.cos(a), cy + r * math.sin(a), 1.6, 0.4, 331.2, 360.0,
              angle=math.degrees(a))
# 102nd-floor drum and stepped antenna
m.cylinder(mast_dark, cx, cy, 2.6, 382.0, 388.0, sides=8)
m.cylinder(mast, cx, cy, 1.6, 388.0, 405.0, sides=8)
m.cylinder(mast_dark, cx, cy, 1.0, 405.0, 422.0, sides=8)
m.cylinder(mast, cx, cy, 0.55, 422.0, 436.0, sides=6)
m.lathe(mast, cx, cy, 436.0, 443.2, 0.35, [(0, 1), (1, 0.15)], sides=6)

m.save()
