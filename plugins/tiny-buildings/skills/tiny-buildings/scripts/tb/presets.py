"""Grammar presets: the defaults a spec starts from. A spec only states what differs from its grammar."""
import copy

GRAMMARS = ['classic', 'stalinist', 'soviet_panel', 'modern_glass', 'house', 'tower', 'church']

# Neutral helper colours. Wall and roof colours must come from evidence (photos, satellite); these are only the
# fallbacks for small parts nobody can see well (frames, glass, steps...).
BASE_COLOURS = {
    'wall': '#cfc6b8', 'glass': '#33414b', 'frame': '#e6e2da', 'door': '#5b3a2a', 'trim': None, 'sill': None,
    'wall_ground': None, 'plinth': '#6f6a66', 'reveal': None, 'reveal_dark': None, 'roof': '#8d8f8f',
    'shop_glass': '#2c3a44', 'shop_frame': '#2b2b2c', 'balcony': None, 'balcony_panel': None, 'railing': '#2a2826',
    'awning': '#7d2f2a', 'canopy': '#8c8a85', 'step': '#8d8a85', 'mullion': '#5b6166', 'spandrel': '#4a5560',
    'glass_rail': '#9fb6c2', 'panel_joint': None, 'parapet': None, 'dormer': None, 'chimney': None, 'fascia': None,
    'roof_flat': None, 'roof_trim': None,
}


def derive_colours(c):
    """Fill the derived roles from the main ones (darker reveals, trim = lighter wall, ...)."""
    def shade(h, f):
        r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
        if f < 1:
            r, g, b = r * f, g * f, b * f
        else:
            k = f - 1
            r, g, b = r + (255 - r) * k, g + (255 - g) * k, b + (255 - b) * k
        return '#%02x%02x%02x' % (int(r), int(g), int(b))
    out = dict(c)
    w = out['wall']
    out['wall_ground'] = out.get('wall_ground') or w
    out['trim'] = out.get('trim') or shade(w, 1.18)
    out['sill'] = out.get('sill') or out['trim']
    out['reveal'] = out.get('reveal') or shade(w, 0.82)
    out['reveal_dark'] = out.get('reveal_dark') or shade(w, 0.5)
    out['balcony'] = out.get('balcony') or out['trim']
    out['balcony_panel'] = out.get('balcony_panel') or out['balcony']
    out['panel_joint'] = out.get('panel_joint') or shade(w, 0.72)
    out['parapet'] = out.get('parapet') or w
    out['dormer'] = out.get('dormer') or out['trim']
    out['chimney'] = out.get('chimney') or shade(w, 0.85)
    out['fascia'] = out.get('fascia') or shade(out['roof'], 0.8)
    out['roof_flat'] = out.get('roof_flat') or out['roof']
    out['roof_trim'] = out.get('roof_trim') or shade(out['roof'], 0.85)
    return out


FACADE = {
    'classic': {
        'kind': 'classic', 'bay_width': 3.4, 'margin': 0.6,
        'window': {'w': 1.35, 'h': 2.0, 'sill': 0.85, 'shape': 'rect', 'mullion': True, 'transom': True},
        'surrounds': True, 'hoods': False, 'sills': True, 'balconies': [],
        'ground': {'style': 'shops', 'doors': 'none', 'door_style': 'portal', 'awnings': False, 'rusticated': False,
                   'plinth': 0.45},
        'bands': [1], 'floor_overrides': [], 'blank_bays': 'none',
    },
    'stalinist': {
        'kind': 'classic', 'bay_width': 3.3, 'margin': 0.8,
        'window': {'w': 1.4, 'h': 1.9, 'sill': 0.9, 'shape': 'rect'},
        'surrounds': True, 'hoods': True, 'balconies': [{'style': 'stone', 'floors': [2], 'bays': 'every 3 from 1'}],
        'ground': {'style': 'shops', 'doors': 'none', 'door_style': 'portal', 'rusticated': True, 'plinth': 0.6},
        'bands': [1, -1], 'floor_overrides': [],
    },
    'soviet_panel': {
        'kind': 'panel', 'bay_width': 3.2, 'margin': 0.4,
        'window': {'w': 1.45, 'h': 1.45, 'sill': 0.9, 'shape': 'rect', 'mullion': True, 'transom': False},
        'surrounds': False, 'hoods': False, 'sills': True, 'panel_joints': True,
        'balconies': [{'style': 'soviet', 'floors': 'upper', 'bays': 'every 2 from 1'}],
        'ground': {'style': 'windows', 'doors': 'none', 'door_style': 'canopy', 'plinth': 0.9},
        'bands': [], 'floor_overrides': [],
    },
    'modern_glass': {
        'kind': 'curtain', 'bay_width': 1.5, 'margin': 0.0,
        'window': {'w': 1.4, 'h': 2.2, 'sill': 0.5, 'shape': 'rect', 'mullion': False, 'transom': False},
        'surrounds': False, 'sills': False, 'balconies': [],
        'ground': {'style': 'glass', 'doors': 'center', 'door_style': 'door', 'plinth': 0.0},
        'bands': [], 'floor_overrides': [], 'spandrel_h': 0.9,
    },
    'house': {
        'kind': 'plain', 'bay_width': 3.0, 'margin': 0.8,
        'window': {'w': 1.1, 'h': 1.4, 'sill': 0.9, 'shape': 'rect', 'mullion': True, 'transom': False},
        'surrounds': False, 'sills': True, 'balconies': [],
        'ground': {'style': 'windows', 'doors': 'center', 'door_style': 'door', 'plinth': 0.4},
        'bands': [], 'floor_overrides': [],
    },
    'tower': {
        'kind': 'plain', 'bay_width': 2.8, 'margin': 0.6,
        'window': {'w': 1.6, 'h': 1.7, 'sill': 0.8, 'shape': 'rect', 'mullion': True, 'transom': False},
        'surrounds': False, 'sills': True, 'panel_joints': False,
        'balconies': [{'style': 'glass', 'floors': 'upper', 'bays': 'every 3 from 1'}],
        'ground': {'style': 'glass', 'doors': 'center', 'door_style': 'canopy', 'plinth': 0.3},
        'bands': [1], 'floor_overrides': [],
    },
    'church': {
        'kind': 'plain', 'bay_width': 4.0, 'margin': 1.2,
        'window': {'w': 0.55, 'h': 1.6, 'sill': 3.2, 'shape': 'arch', 'mullion': False, 'transom': False},
        'surrounds': True, 'sills': False, 'balconies': [],
        'ground': {'style': 'blank', 'doors': 'none', 'door_style': 'portal', 'plinth': 0.5},
        'bands': [], 'floor_overrides': [],
    },
}

PART = {
    'classic': {'floors': 5, 'ground_floor_height': 4.2, 'floor_height': 3.3,
                'cornice': {'type': 'classic', 'depth': 1.0}, 'roof': {'type': 'hipped', 'pitch': 22}},
    'stalinist': {'floors': 6, 'ground_floor_height': 4.4, 'floor_height': 3.4,
                  'cornice': {'type': 'classic', 'depth': 1.3}, 'roof': {'type': 'hipped', 'pitch': 20}},
    'soviet_panel': {'floors': 5, 'ground_floor_height': 2.9, 'floor_height': 2.8,
                     'cornice': {'type': 'none'}, 'roof': {'type': 'flat', 'parapet': 0.5}},
    'modern_glass': {'floors': 10, 'ground_floor_height': 5.0, 'floor_height': 3.8,
                     'cornice': {'type': 'none'}, 'roof': {'type': 'flat', 'parapet': 1.0}},
    'house': {'floors': 2, 'ground_floor_height': 3.0, 'floor_height': 2.9,
              'cornice': {'type': 'none'}, 'roof': {'type': 'gable', 'pitch': 35, 'overhang': 0.4}},
    'tower': {'floors': 16, 'ground_floor_height': 4.5, 'floor_height': 3.0,
              'cornice': {'type': 'simple', 'depth': 0.6}, 'roof': {'type': 'flat', 'parapet': 1.2}},
    'church': {'floors': 1, 'ground_floor_height': 9.0, 'floor_height': 3.0,
               'cornice': {'type': 'simple', 'depth': 0.5}, 'roof': {'type': 'gable', 'pitch': 30}},
}


def merge(base, over):
    """Deep merge: dicts merge key by key, everything else (lists too) is replaced."""
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out
