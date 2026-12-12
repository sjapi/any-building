"""EXAMPLE GENERATOR - STUDY, DON'T COPY: every building needs its own evidence, numbers and code.

Haussmann corner, Boulevard Haussmann x Rue Laffitte, Paris - presets for the facades, bespoke courtyard and roof.

Evidence: OSM relation/1085204 (footprint, 8 levels = 6 + 2 in the mansard); Commons photo of Rue Laffitte
(limestone, iron balconies); Esri imagery (zinc mansard, dormer rows on both streets, an inner courtyard at
x 0..14, y -1.5..7.5 in local metres, read off the satellite grid; party walls to the north and east).
Run: uv run <skill>/scripts/run_generator.py build_paris_haussmann.py
"""
from tb.api import *

m = Model(__file__, 'Haussmann corner, Bd Haussmann x Rue Laffitte', city='Paris', grammar='classic',
          colors={'wall': '#d8cdb8', 'wall_ground': '#cfc3ad', 'trim': '#e4dbc9', 'roof': '#878e92',
                  'roof_flat': '#7d8488', 'frame': '#efece4', 'glass': '#3a4650', 'railing': '#1f1f22',
                  'shop_glass': '#27323b', 'shop_frame': '#1c2a33', 'plinth': '#b9ad97', 'dormer': '#e4dbc9',
                  'door': '#2f3a34', 'courtyard': '#e6dfd2'},
          evidence=[
              {'type': 'osm', 'source': 'OpenStreetMap relation/1085204', 'used_for': 'footprint, 8 levels'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:France - Paris, Rue Laffitte - panoramio.jpg',
               'url': 'https://commons.wikimedia.org/wiki/File:France_-_Paris,_Rue_Laffitte_-_panoramio.jpg',
               'used_for': 'limestone colour, iron balconies of Rue Laffitte'},
              {'type': 'imagery', 'source': 'Esri World Imagery',
               'used_for': 'zinc roof colour, dormer rows, courtyard position, party walls'}],
          limits='The courtyard outline is read off satellite imagery (+-1 m). Shop fronts are generic; '
                 'chimney stacks are left out (not readable in the imagery).',
          camera={'hero_azimuth': 215, 'hero_elevation': 32})

# 1. massing: the OSM block minus the courtyard seen on the satellite (rotated like the street front)
court = rect(6.5, 3.0, 15.0, 9.0, angle=-11.7)
fp = subtract(m.footprint('osm'), court)

# 2. facades from the classic presets (they handle bays, party walls, shops, balconies, cornice)
STREET = [0, 16, 17]                                   # Bd Haussmann, Rue Laffitte, the cut corner
main = m.part(fp, id='main', floors=6, floor_heights=[4.3, 3.0, 3.5, 3.2, 3.1, 2.9], street_edges=STREET,
              facade={'bay_width': 3.1, 'margin': 0.8, 'window': {'w': 1.25, 'h': 2.35, 'sill': 0.35},
                      'surrounds': True, 'hoods': True, 'bands': [2, 5],
                      'floor_overrides': [{'floors': [1], 'window': {'h': 1.7, 'sill': 0.6}, 'hoods': False},
                                          {'floors': [5], 'hoods': False}],
                      'balconies': [{'style': 'iron', 'floors': [2, 5], 'width': 'span', 'depth': 0.7, 'street_only': True},
                                    {'style': 'juliet', 'floors': [3, 4], 'street_only': True}]},
              street={'ground': {'style': 'shops', 'doors': 'every 5 from 2', 'door_style': 'portal',
                                 'rusticated': True, 'plinth': 0.3}},
              other={'surrounds': False, 'hoods': False, 'bands': [], 'bay_width': 2.8},
              edges={'17': {'margin': 0.4, 'ground': {'style': 'shops', 'doors': 'none', 'rusticated': True, 'plinth': 0.3}}},
              cornice={'type': 'classic', 'depth': 0.9},
              roof={'type': 'custom'})                 # the roof is built below
info = m.build_parts()[main]
eave = info['eaves']

# 3. bespoke roof: zinc mansard that runs straight into the party walls (firewalls), not sloping down to them
party = [e['i'] for e in info['edges'] if e['party'] > 0.5]
zf = m.roof_mansard(fp, eave, height=3.6, lower_pitch=62, upper_pitch=14, firewalls=party)

# 4. one arched dormer per window axis on both street fronts (satellite: continuous dormer rows)
g = roof_profile('mansard', height=3.6, lower_pitch=62, upper_pitch=14)
for e in m.edges(fp):
    if e['i'] in (0, 16):
        for s in info['bays'][e['i']]:
            if 1.5 < s < e['len'] - 1.5:
                m.dormer(e['a'], e['b'], e['n'], s, eave, g, w=1.1, h=1.6, style='arch')

m.save()
