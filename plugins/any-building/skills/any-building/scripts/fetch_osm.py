# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1", "numpy", "pillow", "certifi"]
# ///
"""Fetch one OSM building with its parts, neighbours and nearby roads into <dir>/osm.json, in a local metre frame
(x east, y north) centred on the building. Also writes <dir>/evidence/plan.jpg (edge numbers, street edges).

  uv run fetch_osm.py way/218703432 --dir charents-st-4
  uv run fetch_osm.py --lat 40.1772 --lon 44.5126 --dir my-building     (the building that contains the point)

Height cascade (meters): height tag -> (building:levels + roof:levels) x 3.2 -> median of known neighbours within
70 m -> a typical height for the building type -> 12. The source of every height is recorded.
"""
import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shapely.geometry import LineString, MultiPolygon, Point, Polygon  # noqa: E402
from shapely.ops import polygonize, unary_union  # noqa: E402

from tb import net  # noqa: E402
from tb.geo import ENU, clean_polygon, compass, edges, street_edge  # noqa: E402
from tb.outputs import draw_plan  # noqa: E402

LEVEL_M = 3.2
TYPE_DEFAULT = {'house': 7, 'detached': 7, 'semidetached_house': 7, 'terrace': 9, 'garage': 3, 'garages': 3,
                'shed': 3, 'kiosk': 3, 'retail': 5, 'roof': 5, 'apartments': 15, 'residential': 12, 'church': 15,
                'chapel': 8, 'school': 12, 'commercial': 14, 'office': 20, 'industrial': 8, 'warehouse': 8}
ROAD_KINDS = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential',
              'living_street', 'pedestrian', 'motorway_link', 'trunk_link', 'primary_link', 'secondary_link',
              'tertiary_link'}
KEEP_TAGS = ('name', 'building', 'building:part', 'building:levels', 'roof:levels', 'height', 'min_height',
             'building:min_level', 'roof:shape', 'roof:colour', 'roof:material', 'roof:height', 'roof:direction',
             'roof:orientation', 'building:colour', 'building:material', 'addr:street', 'addr:housenumber',
             'start_date', 'architect', 'architecture', 'wikidata', 'wikipedia', 'wikimedia_commons', 'amenity',
             'historic', 'heritage', 'religion', 'denomination', 'layer', 'location')


def num(v):
    if v is None:
        return None
    m = re.match(r'\s*([0-9]+(?:[.,][0-9]+)?)', str(v))
    return float(m[1].replace(',', '.')) if m else None


def polygon_ll(el):
    """lon/lat shapely polygon of a closed way or multipolygon relation (with `out geom`)."""
    try:
        if el['type'] == 'way':
            pts = [(p['lon'], p['lat']) for p in el.get('geometry', [])]
            if len(pts) < 4 or pts[0] != pts[-1]:
                return None
            return Polygon(pts).buffer(0)
        lines = {'outer': [], 'inner': []}
        for m in el.get('members', []):
            if m['type'] == 'way' and m.get('geometry') and m.get('role') in lines:
                lines[m['role']].append(LineString([(p['lon'], p['lat']) for p in m['geometry']]))
        if not lines['outer']:
            return None
        outer = unary_union(list(polygonize(unary_union(lines['outer']))))
        if lines['inner']:
            outer = outer.difference(unary_union(list(polygonize(unary_union(lines['inner'])))))
        return outer.buffer(0)
    except Exception:
        return None


def local_poly(pll, enu):
    import numpy as np
    import shapely
    return shapely.transform(pll, lambda c: np.column_stack(enu.to_local(c[:, 0], c[:, 1])))


def rings_of(poly):
    poly = clean_polygon(poly, 0.25)
    return [[[round(x, 2), round(y, 2)] for x, y in list(poly.exterior.coords)[:-1]]] + \
           [[[round(x, 2), round(y, 2)] for x, y in list(r.coords)[:-1]] for r in poly.interiors]


def height_of(t):
    h = num(t.get('height'))
    if h:
        return h, 'osm height'
    lv = num(t.get('building:levels'))
    if lv:
        return (lv + (num(t.get('roof:levels')) or 0)) * LEVEL_M, 'osm levels x 3.2'
    return None, None


OSM_API = 'https://api.openstreetmap.org/api/0.6'


def _api_geom(raw):
    """OSM API 0.6 JSON -> Overpass-like elements: ways get `geometry`, relation members get theirs."""
    nodes = {e['id']: e for e in raw['elements'] if e['type'] == 'node'}
    ways = {}
    for e in raw['elements']:
        if e['type'] == 'way':
            pts = [nodes[n] for n in e.get('nodes', []) if n in nodes]
            if len(pts) == len(e.get('nodes', [])):
                ways[e['id']] = dict(e, geometry=[{'lat': n['lat'], 'lon': n['lon']} for n in pts])
    rels = {}
    for e in raw['elements']:
        if e['type'] == 'relation':
            mem = [dict(m, geometry=ways[m['ref']]['geometry']) if m['type'] == 'way' and m['ref'] in ways else m
                   for m in e.get('members', [])]
            rels[e['id']] = dict(e, members=mem)
    return ways, rels


def osm_api_elements(typ, oid, lat, lon, radius):
    """Fallback when every Overpass server is down: the main OSM API (no key, light use only).
    Target from /{type}/{id}/full, surroundings from /map?bbox= (small box around it)."""
    import math
    target = None
    if typ:
        print(f'  falling back to the OpenStreetMap API for {typ}/{oid}', file=sys.stderr, flush=True)
        ways, rels = _api_geom(net.get_json(f'{OSM_API}/{typ}/{oid}/full.json', gap=1.5))
        target = (ways if typ == 'way' else rels).get(int(oid))
        if target is None:
            sys.exit(f'{typ}/{oid} not found through the OpenStreetMap API either')
        pll = polygon_ll(target)
        if pll is None or pll.is_empty:
            sys.exit(f'{typ}/{oid} has no closed outline')
        lon, lat = pll.centroid.x, pll.centroid.y
        minx, miny, maxx, maxy = pll.bounds
    else:
        minx = maxx = lon
        miny = maxy = lat
    r = radius + 30
    dlat = r / 111320
    dlon = r / (111320 * math.cos(math.radians(lat)))
    bbox = f'{minx - dlon:.6f},{miny - dlat:.6f},{maxx + dlon:.6f},{maxy + dlat:.6f}'
    els = []
    try:
        ways, rels = _api_geom(net.get_json(f'{OSM_API}/map.json?bbox={bbox}', gap=1.5, timeout=120))
        els = [e for e in list(ways.values()) + list(rels.values())
               if any(k in e.get('tags', {}) for k in ('building', 'building:part', 'highway'))]
    except RuntimeError as e:
        print(f'  surroundings not available from the OSM API ({e}); continuing with the building only',
              file=sys.stderr, flush=True)
    if target is None:
        from shapely.geometry import Point
        pt = Point(lon, lat)
        hits = [e for e in els if 'building' in e.get('tags', {}) and (p := polygon_ll(e)) is not None and p.contains(pt)]
        if not hits:
            sys.exit('no building outline contains that point (OpenStreetMap API fallback)')
        target = min(hits, key=lambda e: polygon_ll(e).area)
    key = (target['type'], target['id'])
    return {'elements': [target] + [e for e in els if (e['type'], e['id']) != key]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('id', nargs='?', help='way/123 or relation/123')
    ap.add_argument('--lat', type=float)
    ap.add_argument('--lon', type=float)
    ap.add_argument('--dir', required=True, help='output folder (the model slug folder)')
    ap.add_argument('--radius', type=float, default=90, help='neighbours / roads radius in m')
    a = ap.parse_args()
    out = Path(a.dir)
    (out / 'evidence').mkdir(parents=True, exist_ok=True)
    if a.id:
        typ, _, oid = a.id.partition('/')
        if typ not in ('way', 'relation') or not oid.isdigit():
            sys.exit('id must look like way/123 or relation/123 (buildings are ways or relations, not nodes)')
        sel = f'{typ}({oid})'
    elif a.lat is not None and a.lon is not None:
        sel = f'is_in({a.lat},{a.lon})->.a; (way(pivot.a)["building"];relation(pivot.a)["building"];)'
    else:
        sys.exit('give an OSM id or --lat/--lon')
    q = f"""[out:json][timeout:120];
{sel}->.t;
.t out body geom;
(way["building"](around.t:{a.radius});relation["building"](around.t:{a.radius});
 way["building:part"](around.t:{a.radius});relation["building:part"](around.t:{a.radius});
 way["highway"](around.t:{a.radius + 30}););
out body geom;"""
    try:
        data = net.overpass(q)
    except RuntimeError as e:
        print(f'  {e}', file=sys.stderr, flush=True)
        typ_, _, oid_ = (a.id or '').partition('/')
        data = osm_api_elements(typ_ or None, oid_, a.lat, a.lon, a.radius)
    els = data['elements']
    if not els:
        sys.exit('Overpass returned nothing: wrong id, or no building contains that point.')
    target = els[0]
    tid = f"{target['type']}/{target['id']}"
    pll = polygon_ll(target)
    if pll is None or pll.is_empty:
        sys.exit(f'{tid} has no closed outline (is it a building way or multipolygon?)')
    if isinstance(pll, MultiPolygon):
        pll = max(pll.geoms, key=lambda g: g.area)
    c = pll.centroid
    enu = ENU(c.y, c.x)
    tpoly = clean_polygon(local_poly(pll, enu), 0.25)
    tt = target.get('tags', {})
    parts, neighbours, roads, seen = [], [], [], {tid}
    for e in els[1:]:
        key = f"{e['type']}/{e['id']}"
        if key in seen:
            continue
        seen.add(key)
        t = e.get('tags', {})
        if e['type'] == 'way' and 'highway' in t and 'building' not in t:
            if t['highway'] in ROAD_KINDS and t.get('tunnel') in (None, 'no') and t.get('area') != 'yes':
                roads.append({'id': key, 'highway': t['highway'], 'name': t.get('name'),
                              'line': [[round(v, 2) for v in enu.to_local(p['lon'], p['lat'])] for p in e['geometry']]})
            continue
        if t.get('location') == 'underground' or str(t.get('layer', '')).startswith('-'):
            continue
        p = polygon_ll(e)
        if p is None or p.is_empty:
            continue
        lp = local_poly(p, enu)
        if isinstance(lp, MultiPolygon):
            lp = max(lp.geoms, key=lambda g: g.area)
        if lp.area < 2:
            continue
        h, src = height_of(t)
        item = {'id': key, 'tags': {k: v for k, v in t.items() if k in KEEP_TAGS}, 'rings': rings_of(lp),
                'height': round(h, 1) if h else None, 'height_source': src,
                'min_height': num(t.get('min_height')) or (num(t.get('building:min_level')) or 0) * LEVEL_M}
        is_part = t.get('building:part', 'no') != 'no' and 'building' not in t
        if is_part and lp.intersection(tpoly).area > 0.5 * lp.area:
            parts.append(item)
        elif not is_part and not (lp.intersection(tpoly).area > 0.8 * min(lp.area, tpoly.area)):
            neighbours.append(item)
    # height cascade for neighbours without one
    known = [n for n in neighbours if n['height']]
    for n in neighbours:
        if n['height']:
            continue
        kind = n['tags'].get('building')
        np_ = Polygon(n['rings'][0])
        near = [k['height'] for k in known if Polygon(k['rings'][0]).distance(np_) < 70]
        if kind in TYPE_DEFAULT:
            n['height'], n['height_source'] = TYPE_DEFAULT[kind], f'type default ({kind})'
        elif len(near) >= 3:
            n['height'], n['height_source'] = round(statistics.median(near), 1), 'median of neighbours'
        else:
            n['height'], n['height_source'] = 12, 'fallback'
    h, src = height_of(tt)
    if not h:
        near = [k['height'] for k in known if Polygon(k['rings'][0]).distance(tpoly) < 70]
        if len(near) >= 3:
            h, src = statistics.median(near), 'median of neighbours'
        elif tt.get('building') in TYPE_DEFAULT:
            h, src = TYPE_DEFAULT[tt['building']], f'type default ({tt["building"]})'
        else:
            h, src = 12, 'fallback'
    lv = num(tt.get('building:levels'))
    result = {
        'origin': {'lat': round(enu.lat, 7), 'lon': round(enu.lon, 7)},
        'frame': 'local metres: x east, y north, z up; origin = footprint centroid',
        'target': {'id': tid, 'tags': {k: v for k, v in tt.items() if k in KEEP_TAGS}, 'rings': rings_of(tpoly),
                   'area_m2': round(tpoly.area, 1)},
        'height': {'suggested_m': round(h, 1), 'source': src, 'levels': lv,
                   'suggested_floors': int(lv) if lv else max(1, round(h / LEVEL_M)),
                   'roof_shape': tt.get('roof:shape'), 'roof_colour': tt.get('roof:colour'),
                   'building_colour': tt.get('building:colour'), 'material': tt.get('building:material')},
        'parts': parts,
        'neighbours': sorted(neighbours, key=lambda n: Polygon(n['rings'][0]).distance(tpoly))[:150],
        'roads': roads,
        'attribution': '© OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright)',
        'fetched': time.strftime('%Y-%m-%d'),
    }
    # edge table
    rl = [(LineString(r['line']), r.get('name') or r['highway']) for r in roads if len(r['line']) >= 2]
    table = []
    from tb.builder import blocks_walls
    nbp = [(Polygon(n['rings'][0]).buffer(0.4), n['height']) for n in neighbours if blocks_walls(n)]
    for i, (p, q_, n) in enumerate(edges(tpoly)):
        L = LineString([p, q_])
        road = street_edge(p, q_, n, rl)
        mid = Point((p[0] + q_[0]) / 2 + n[0] * 0.4, (p[1] + q_[1]) / 2 + n[1] * 0.4)
        party = next((hh for poly, hh in nbp if poly.contains(mid)), None)
        table.append({'i': i, 'len': round(L.length, 1), 'faces': compass(n)[0], 'street': road,
                      'neighbour_against_mid': party})
    result['edges'] = table
    (out / 'osm.json').write_text(json.dumps(result, ensure_ascii=False, indent=1))
    report = {'parts': [{'id': 'osm', 'edges': [{'i': e['i'], 'street': bool(e['street']),
                                                  'party': 1.0 if e['neighbour_against_mid'] else 0.0} for e in table]}]}
    draw_plan(out / 'evidence' / 'plan.jpg', {'osm': tpoly}, result, report)
    print(json.dumps({'id': tid, 'name': tt.get('name'), 'address': ' '.join(x for x in (tt.get('addr:street'), tt.get('addr:housenumber')) if x),
                      'origin': result['origin'], 'area_m2': result['target']['area_m2'], 'height': result['height'],
                      'parts': [(p_['id'], p_['height'], p_['tags'].get('roof:shape')) for p_ in parts],
                      'neighbours': len(neighbours), 'roads': len(roads), 'edges': table,
                      'wrote': [str(out / 'osm.json'), str(out / 'evidence' / 'plan.jpg')]}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
