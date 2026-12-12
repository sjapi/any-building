"""EXAMPLE GENERATOR - STUDY, DON'T COPY: every building needs its own evidence, numbers and code.

Ushynskoho St 5, Kyiv - a five-storey brick khrushchyovka (1960s), built from library primitives.

Evidence: OSM way/32696030 (footprint, 5 levels, brick); Commons photos of the street and district (tan brick,
low hipped slate roofs, stacked balconies, entrances with small canopies); Esri imagery (hipped roof, 3 chimney
stacks along the ridge).  Run: uv run <skill>/scripts/run_generator.py build_kyiv_khrushchyovka.py
"""
from tb.api import *

m = Model(__file__, 'Ushynskoho St 5, Kyiv (brick khrushchyovka)', city='Kyiv', grammar='soviet_panel',
          colors={'wall': '#b39478', 'plinth': '#7c746b', 'roof': '#959186', 'fascia': '#8a857a', 'trim': '#c4ab92',
                  'frame': '#ece9e2', 'glass': '#3d4a52', 'balcony': '#c9c4ba', 'balcony_panel': '#d8d2c4',
                  'door': '#6e4b35', 'canopy': '#a9a49a', 'chimney': '#9c7f66'},
          evidence=[
              {'type': 'osm', 'source': 'OpenStreetMap way/32696030', 'used_for': 'footprint, 5 levels, brick'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Ushynskoho Street, Kyiv (1).jpg',
               'url': 'https://commons.wikimedia.org/wiki/File:Ushynskoho_Street,_Kyiv_(1).jpg',
               'used_for': 'street from above: hipped roofs, balcony columns'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Житловий масив на Чоколівці.jpg',
               'url': 'https://commons.wikimedia.org/wiki/File:%D0%96%D0%B8%D1%82%D0%BB%D0%BE%D0%B2%D0%B8%D0%B9_%D0%BC%D0%B0%D1%81%D0%B8%D0%B2_%D0%BD%D0%B0_%D0%A7%D0%BE%D0%BA%D0%BE%D0%BB%D1%96%D0%B2%D1%86%D1%96.jpg',
               'used_for': 'district: tan brick, slate hipped roofs, stacked balconies (not this exact house)'},
              {'type': 'imagery', 'source': 'Esri World Imagery', 'used_for': 'roof shape and colour, chimneys'}],
          limits='No photo of this exact house: wall colour is the district\'s tan brick; entrance and balcony '
                 'positions follow the typical 1-464 / brick series layout.')

poly = m.footprint('osm')
levels = [0, 3.1, 5.9, 8.7, 11.5, 14.3]            # ground 3.1 m, then 2.8 m (Soviet norm)
top = levels[-1]
lod = m.lod
corner = m.corners(poly)

ENTRANCE_SIDE = 0                                   # the long NW wall faces the yard with the entrances
ENTRANCES = {3, 8, 13, 18}                          # bay numbers: 4 stairwells
BALCONIES = {0: [1, 6, 11, 16, 21, 23], 2: 'every 3 from 1'}
GLAZED = {2: [4, 10, 16]}                           # some owners glazed their balconies in

for e in m.edges(poly):
    F = m.wall(e['a'], e['b'], e['n'])
    L, i = e['len'], e['i']
    cs = bays(0.5, L - 0.5, 3.2)
    stair = ENTRANCES if i == ENTRANCE_SIDE else set()
    holes = []
    for k in stair:                                  # entrance door + half-level stairwell windows above it
        holes.append(door(F, cs[k], w=1.3, h=2.2, z=0.45, canopy=True, lod=lod))
        for j in range(1, 5):
            holes.append(window(F, cs[k], levels[j] - 0.45, w=1.2, h=1.2, lod=lod))
    window_grid(F, 0.5, L - 0.5, levels, w=1.4, h=1.45, sill=0.85, pitch=3.2,
                skip=lambda j, k: k in stair, holes=holes, lod=lod)
    for s0, s1 in ((0, 0.5), (L - 0.5, L)):         # solid strips at the corners
        F.rect('wall', s0, s1, 0, top)
    F.slab('plinth', 0, L, 0, 0.8, 0.05, sides=(False, False), top=True)
    cornice(F, 0, L, top, depth=0.35, kind='simple', ends=corner[i])
    for k, c in enumerate(cs):
        if i in BALCONIES and pick(BALCONIES[i], k, len(cs)):
            glazed = i in GLAZED and k in GLAZED[i]
            for j in range(1, 5):
                style = 'soviet_glazed' if glazed and j in (2, 3) else 'soviet'
                balcony(F, style, c - 1.35, c + 1.35, levels[j], lod=lod)

zf = m.roof_hipped(poly, top, pitch=18, overhang=0.35)
for u in (-0.3, 0.0, 0.3):                          # chimney stacks on the ridge (satellite)
    x, y = m.at_frac(poly, u, 0.05)
    m.box('chimney', x, y, 0.9, 0.6, zf(x, y) - 0.3, zf(x, y) + 1.1)

m.save()
