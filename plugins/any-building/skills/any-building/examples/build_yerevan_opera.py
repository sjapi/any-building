"""EXAMPLE GENERATOR - STUDY, DON'T COPY: every building needs its own evidence, numbers and code.

Armenian National Opera and Ballet Theatre, Yerevan (Alexander Tamanian, 1933-1953) - an odd landmark built
mostly from bespoke geometry on top of the library primitives.

Evidence
- OSM relation/1267677: the whole outline (two round halls, side wings with courtyards); building:part
  way/412870637: the tall central block.
- Wikimedia Commons photos (2007-2016): both halls have the same drum: a two-row ground storey with pilasters, a
  heavy main cornice, then a set-back colonnade storey and an attic; arched ground windows on the south (opera)
  front, square-headed on the north (Khachaturian hall); big arches into the side courtyards; grey felsite walls,
  brown wooden frames.
- Esri imagery: flat light roofs, the tall block's shadow, the colonnade terrace ring.
Run: uv run <skill>/scripts/run_generator.py build_yerevan_opera.py
"""
from tb.api import *

m = Model(__file__, 'Opera and Ballet Theatre, Yerevan', city='Yerevan', grammar='classic',
          colors={'wall': '#a4a39b', 'wall_ground': '#9d9c94', 'trim': '#b6b4ab', 'roof_flat': '#c2beb2',
                  'parapet': '#a9a79f', 'roof_trim': '#b6b4ab', 'frame': '#6e4a32', 'glass': '#36424b',
                  'plinth': '#7d7b75', 'reveal_dark': '#3f403e', 'sill': '#b6b4ab', 'reveal': '#96958d'},
          evidence=[
              {'type': 'osm', 'source': 'OpenStreetMap relation/1267677 and way/412870637',
               'used_for': 'outline of the halls and wings, the courtyards, the tall central block'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Aram Khchaturyan Monument in Yerevan.jpg',
               'used_for': 'north hall: pilasters, two window rows, colonnade storey, colour'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Opera House, Yerevan (5211184249).jpg',
               'used_for': 'south front: arched ground windows, colonnade, central block behind'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Freedom sq. Yerevan.jpg',
               'used_for': 'aerial: the tall central block with its attic, flat roofs'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Армянский театр оперы и балета2.JPG',
               'used_for': 'the big arch into a side courtyard'},
              {'type': 'imagery', 'source': 'Esri World Imagery', 'used_for': 'roof colour, terrace ring, shadow'}],
          limits='Window counts on the halls follow the OSM outline segments (one axis per segment), not a '
                 'count from photos. The central block is a simplified box with an attic; its real roof has '
                 'more steps. Sculpture, lamp posts and the monuments in front are left out.',
          camera={'hero_azimuth': 200, 'hero_elevation': 30})
lod = m.lod

fp = m.footprint('osm')                       # outer ring + the two side courtyards (holes)
tower_fp = m.footprint('osm:way/412870637')
outer = list(fp.exterior.coords)[:-1]

# --- the two round halls: circles fitted to the curved OSM walls ----------------------------------------------
SOUTH, NORTH = 'south', 'north'
arcs = {SOUTH: [p for p in outer if p[1] < -29 and abs(p[0]) < 40], NORTH: [p for p in outer if p[1] > 29 and abs(p[0]) < 40]}
halls = {k: fit_circle(v) for k, v in arcs.items()}
print('hall circles', {k: (tuple(round(c, 1) for c in v[0]), round(v[1], 1)) for k, v in halls.items()})

PODIUM = 13.0                                 # main cornice of halls and wings
COL_TOP = 19.6                                # colonnade storey
ATTIC = 21.8
TOWER = 32.0


def hall_of(x, y):
    for k, (c, r) in halls.items():
        if abs(math.dist((x, y), c) - r) < 2.5:
            return k
    return None


# --- 1. the podium: every wall of the outline, with pilasters and two window rows --------------------------------
corners = m.corners(fp)
for e in m.edges(fp):
    F = m.wall(e['a'], e['b'], e['n'])
    L, i = e['len'], e['i']
    mid = ((e['a'][0] + e['b'][0]) / 2, (e['a'][1] + e['b'][1]) / 2)
    hall = hall_of(*mid)
    courtyard = i >= len(outer)
    if L < 1.0:
        F.rect('wall', 0, L, 0, PODIUM)
        continue
    big_arch = not courtyard and hall is None and e['faces'] in ('E', 'W') and 8 < L < 11   # into the courtyards
    if big_arch:
        arch_row(F, 0, L, 0.0, PODIUM - 1.2, count=1, pier=2.6, depth=2.5, back='reveal_dark', lod=lod)
        F.rect('wall', 0, L, PODIUM - 1.2, PODIUM)
        for s in (1.0, L - 1.0):
            column(F, s, 0.4, PODIUM - 1.6, d=-0.6, r=0.38)
    else:
        n = max(1, round(L / (5.4 if hall else 3.9)))
        arched = hall == SOUTH
        holes = []
        cs = bays(0, L, L / n, n)
        for c in cs:
            if L < 2.2:
                break
            w = min(2.2 if hall else 1.5, L / n - 1.1)
            holes.append(window(F, c, 0.9, w=w, h=5.0 if hall else 3.6, arched=arched, sill=False, lod=lod))
            holes.append(window(F, c, 7.6, w=w * 0.8, h=2.6, surrounds=True, lod=lod))
        wall_with_holes(F, 0, L, 0, PODIUM, holes)
        if hall:                                 # pilasters on the segment joints
            for s in (0.25, L - 0.25):
                F.slab('trim', s - 0.25, s + 0.25, 0.6, PODIUM - 0.9, 0.22, top=True)
    F.slab('plinth', 0, L, 0, 0.6, 0.12, sides=(False, False), top=True)
    band(F, 0, L, 6.9, height=0.35, proj=0.12, ends=corners[i])
    cornice(F, 0, L, PODIUM, depth=1.1, kind='simple' if courtyard else 'classic', ends=corners[i], lod=lod,
            modillion_pitch=1.0)
m.roof_flat(fp, PODIUM)

# --- 2. the colonnade drums on both halls ------------------------------------------------------------------------
tower_zone = tower_fp.buffer(0.3, join_style='mitre')
for k, (c, R) in halls.items():
    r_in = R - 2.6                         # set back: satellite terrace ring + photos
    # keep the half of the circle away from the central block
    cut = halfplane((1, c[1] + 6), (0, c[1] + 6)) if k == SOUTH else halfplane((0, c[1] - 6), (1, c[1] - 6))
    drum = subtract(clip(circle(c[0], c[1], r_in, 40), cut), tower_zone)
    if drum.geom_type == 'MultiPolygon':
        drum = max(drum.geoms, key=lambda g: g.area)
    for e in m.edges(drum):
        F = m.wall(e['a'], e['b'], e['n'], z0=PODIUM)
        L = e['len']
        on_arc = abs(math.dist(((e['a'][0] + e['b'][0]) / 2, (e['a'][1] + e['b'][1]) / 2), c) - r_in) < 0.3
        if not on_arc or L < 1.0:
            F.rect('wall', 0, L, 0, ATTIC - PODIUM)
            continue
        h = window(F, L / 2, 0.6, w=min(1.8, L - 1.2), h=4.2, lod=lod)
        wall_with_holes(F, 0, L, 0, ATTIC - PODIUM, [h])
        column(F, 0.0, 0.0, COL_TOP - PODIUM, d=-1.2, r=0.38, sides=10 if lod >= 2 else 6)
    ring_ = subtract(clip(circle(c[0], c[1], r_in + 1.9, 40), cut), tower_zone, circle(c[0], c[1], r_in - 0.05, 40))
    m.prism('trim', ring_, COL_TOP, COL_TOP + 0.9, top='trim')      # entablature over the columns
    m.roof_flat(drum, ATTIC, parapet=0.6)

# --- 3. the tall central block with its attic ---------------------------------------------------------------------
levels = [PODIUM + 3.8 * j for j in range(6)][:5] + [TOWER]
corners_t = m.corners(tower_fp)
for e in m.edges(tower_fp):
    F = m.wall(e['a'], e['b'], e['n'])
    L = e['len']
    F.rect('wall', 0, L, 0, PODIUM)              # hidden behind the drums, closes the box
    if L > 4:
        window_grid(F, 0, L, levels, w=1.3, h=1.9, sill=1.0, pitch=5.0, lod=lod)
    else:
        F.rect('wall', 0, L, PODIUM, TOWER)
    cornice(F, 0, L, TOWER, depth=1.0, kind='classic', ends=corners_t[e['i']], lod=lod)
m.roof_flat(tower_fp, TOWER)
ax, ay = m.at_frac(tower_fp, 0, 0)
attic = clip(rect(ax, ay, 22.0, 60.0), inset(tower_fp, 2.5))     # the raised middle of the attic (photos)
m.prism('wall', attic, TOWER, TOWER + 3.0, top='roof_flat')
for e in m.edges(attic):
    cornice(m.wall(e['a'], e['b'], e['n']), 0, e['len'], TOWER + 3.0, depth=0.5, kind='simple',
            ends=m.corners(attic)[e['i']])

m.save()
