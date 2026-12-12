# /// script
# requires-python = ">=3.10"
# dependencies = ["certifi"]
# ///
"""Find the OpenStreetMap building the user means.

  uv run resolve.py "Charents St 4, Yerevan"
  uv run resolve.py "40.1772, 44.5126"
  uv run resolve.py https://www.openstreetmap.org/way/123456
  uv run resolve.py "https://www.google.com/maps/place/.../@40.17,44.51,18z"   (only the coordinates are read)

Prints candidate buildings (OSM id, name, address, levels, height, distance) as JSON. Pick one and pass its id to
fetch_osm.py. Uses Nominatim (max 1 request/s) and Overpass with an honest User-Agent.
"""
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb import net  # noqa: E402

NOMINATIM = 'https://nominatim.openstreetmap.org/search'


def parse(q):
    q = q.strip()
    m = re.search(r'openstreetmap\.org/(way|relation|node)/(\d+)', q)
    if m:
        return {'osm': f'{m[1]}/{m[2]}'}
    m = re.fullmatch(r'(way|relation|node)[/ ](\d+)', q)
    if m:
        return {'osm': f'{m[1]}/{m[2]}'}
    for pat in (r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)', r'@(-?\d+\.\d+),(-?\d+\.\d+)', r'[?&](?:q|ll|query)=(-?\d+\.\d+),\s*(-?\d+\.\d+)'):
        m = re.search(pat, q)
        if m:
            return {'lat': float(m[1]), 'lon': float(m[2])}
    if re.search(r'(goo\.gl|maps\.app)', q):
        sys.exit('Short Google Maps links cannot be read without opening Google. Ask the user for the full link, '
                 'the address, or the coordinates (right-click the map -> copy the numbers).')
    m = re.fullmatch(r'(-?\d{1,2}\.\d+)\s*[, ]\s*(-?\d{1,3}\.\d+)', q)
    if m:
        return {'lat': float(m[1]), 'lon': float(m[2])}
    return {'text': q}


def dist_m(lat1, lon1, lat2, lon2):
    k = math.pi / 180
    x = (lon2 - lon1) * k * math.cos((lat1 + lat2) / 2 * k)
    return 6371000 * math.hypot(x, (lat2 - lat1) * k)


def buildings_at(lat, lon, radius=40):
    inside = net.overpass(f"""[out:json][timeout:60];
is_in({lat},{lon})->.a;
(way(pivot.a)["building"];relation(pivot.a)["building"];);
out tags center;""")['elements']
    near = net.overpass(f"""[out:json][timeout:60];
(way["building"](around:{radius},{lat},{lon});relation["building"](around:{radius},{lat},{lon}););
out tags center;""")['elements']
    inside_ids = {f"{e['type']}/{e['id']}" for e in inside}
    seen, out = set(), []
    for e in inside + near:
        key = f"{e['type']}/{e['id']}"
        if key in seen:
            continue
        seen.add(key)
        c = e.get('center', {})
        t = e.get('tags', {})
        out.append({'id': key, 'name': t.get('name') or t.get('name:en'),
                    'address': ' '.join(x for x in (t.get('addr:street'), t.get('addr:housenumber')) if x) or None,
                    'building': t.get('building'), 'levels': t.get('building:levels'), 'height': t.get('height'),
                    'distance_m': round(dist_m(lat, lon, c.get('lat', lat), c.get('lon', lon)), 1),
                    'contains_point': key in inside_ids, 'lat': c.get('lat'), 'lon': c.get('lon')})
    out.sort(key=lambda o: (not o['contains_point'], o['distance_m']))
    return out[:8]


def main():
    if len(sys.argv) >= 2 and sys.argv[1] in ('-h', '--help'):
        print(__doc__)
        return
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    q = parse(' '.join(sys.argv[1:]))
    result = {'query': q, 'candidates': []}
    if 'osm' in q:
        result['candidates'].append({'id': q['osm'], 'note': 'given directly'})
    elif 'lat' in q:
        result['candidates'] = buildings_at(q['lat'], q['lon'])
    else:
        hits = net.get_json(NOMINATIM, {'q': q['text'], 'format': 'jsonv2', 'limit': 5, 'addressdetails': 1})
        result['geocoder'] = [{'osm': f"{h['osm_type']}/{h['osm_id']}", 'name': h.get('display_name'),
                               'class': h.get('category') or h.get('class'), 'type': h.get('type'),
                               'lat': float(h['lat']), 'lon': float(h['lon'])} for h in hits]
        if not hits:
            sys.exit(json.dumps({'error': 'Nominatim found nothing. Try another spelling, the local-language name, '
                                          'or coordinates.', 'query': q}, ensure_ascii=False))
        top = result['geocoder'][0]
        for hit in result['geocoder']:
            if hit['osm'].startswith(('way/', 'relation/')) and hit['class'] == 'building':
                result['candidates'].append({'id': hit['osm'], 'name': hit['name'], 'note': 'a geocoder hit that is a building'})
                top = hit
                break
        result['candidates'] += [c for c in buildings_at(top['lat'], top['lon'])
                                 if c['id'] not in {x['id'] for x in result['candidates']}]
    result['attribution'] = 'Data © OpenStreetMap contributors, ODbL 1.0. Geocoding: Nominatim.'
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
