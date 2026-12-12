# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "certifi"]
# ///
"""Collect photo evidence into <dir>/evidence/photos/ and list it in <dir>/evidence/photos.json.

  uv run fetch_photos.py --dir charents-st-4                       # Wikimedia Commons around the building
  uv run fetch_photos.py --dir charents-st-4 --search "Charents street Yerevan"
  uv run fetch_photos.py --dir x --url https://example.org/a.jpg --file ~/Desktop/my_photo.jpg

Sources, in the order to trust them: the user's own files and links (--file, --url), Wikimedia Commons (no key;
geosearch around the building and an optional text search), Mapillary street photos only when MAPILLARY_TOKEN is set
in the environment. Each entry records source, author, license, page URL, date and, when the photo has a camera
position, its distance and the compass side of the building it looks at. Thumbnails only (1024 px).
"""
import argparse
import html
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb import net  # noqa: E402

COMMONS = 'https://commons.wikimedia.org/w/api.php'
SIDES = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']


def strip(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s or '')).strip()


def geo(lat, lon, plat, plon):
    k = math.pi / 180
    dx = (plon - lon) * k * math.cos(lat * k) * 6371000
    dy = (plat - lat) * k * 6371000
    d = math.hypot(dx, dy)
    # the camera stands at (dx, dy) from the building: it sees the side facing the camera
    side = SIDES[int(((math.degrees(math.atan2(dx, dy)) + 360) % 360 + 22.5) // 45) % 8]
    return round(d), side


def commons(params):
    base = {'action': 'query', 'format': 'json', 'prop': 'imageinfo|coordinates', 'iiprop': 'url|extmetadata|size',
            'iiurlwidth': 1024, 'colimit': 50}
    base.update(params)
    data = net.get_json(COMMONS, base)
    return list((data.get('query') or {}).get('pages', {}).values())


def save(url, path):
    path.write_bytes(net.get(url, gap=0.5))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dir', required=True)
    ap.add_argument('--lat', type=float)
    ap.add_argument('--lon', type=float)
    ap.add_argument('--radius', type=int, default=120)
    ap.add_argument('--search', help='Commons text search (e.g. the building name and city)')
    ap.add_argument('--url', action='append', default=[], help='a photo URL the user gave (repeatable)')
    ap.add_argument('--file', action='append', default=[], help="a user's photo file (repeatable)")
    ap.add_argument('--limit', type=int, default=12)
    a = ap.parse_args()
    out = Path(a.dir)
    pdir = out / 'evidence' / 'photos'
    pdir.mkdir(parents=True, exist_ok=True)
    lat, lon = a.lat, a.lon
    if lat is None and (out / 'osm.json').exists():
        o = json.loads((out / 'osm.json').read_text())['origin']
        lat, lon = o['lat'], o['lon']
    index_path = out / 'evidence' / 'photos.json'
    items = json.loads(index_path.read_text()) if index_path.exists() else []
    have = {i.get('url') or i.get('file') for i in items}

    for f in a.file:
        src = Path(f).expanduser()
        if not src.exists():
            print('missing file', src)
            continue
        dst = pdir / f'user_{src.name}'
        if str(dst) not in have:
            shutil.copy(src, dst)
            items.append({'type': 'photo', 'source': 'user', 'file': str(dst), 'license': 'provided by the user',
                          'author': 'the user', 'used_for': ''})
    for k, u in enumerate(a.url):
        if u in have:
            continue
        ext = '.png' if u.lower().endswith('.png') else '.jpg'
        dst = pdir / f'url_{len(items)}{ext}'
        try:
            save(u, dst)
            items.append({'type': 'photo', 'source': 'link from the user', 'url': u, 'file': str(dst),
                          'license': 'unknown: ask the user before sharing the model with this credit',
                          'used_for': ''})
        except RuntimeError as e:
            print('could not download', u, e)

    pages = []
    if lat is not None:
        pages += commons({'generator': 'geosearch', 'ggscoord': f'{lat}|{lon}', 'ggsradius': min(a.radius, 10000),
                          'ggsnamespace': 6, 'ggslimit': 40})
    if a.search:
        pages += commons({'generator': 'search', 'gsrsearch': f'{a.search} filetype:bitmap', 'gsrnamespace': 6,
                          'gsrlimit': 20})
    seen = set()
    got = 0
    for p in pages:
        if p.get('pageid') in seen or not p.get('imageinfo'):
            continue
        seen.add(p['pageid'])
        ii = p['imageinfo'][0]
        meta = ii.get('extmetadata', {})
        page = ii.get('descriptionurl')
        if page in have:
            continue
        lic = strip(meta.get('LicenseShortName', {}).get('value'))
        if not lic or 'fair use' in lic.lower():
            continue
        entry = {'type': 'photo', 'source': 'Wikimedia Commons', 'title': p.get('title'), 'url': page,
                 'author': strip(meta.get('Artist', {}).get('value'))[:120], 'license': lic,
                 'date': strip(meta.get('DateTimeOriginal', {}).get('value'))[:20], 'used_for': ''}
        c = (p.get('coordinates') or [{}])[0]
        if c.get('lat') is not None and lat is not None:
            entry['distance_m'], entry['sees_side'] = geo(lat, lon, c['lat'], c['lon'])
        thumb = ii.get('thumburl') or ii.get('url')
        dst = pdir / f'commons_{p["pageid"]}.jpg'
        try:
            save(thumb, dst)
        except RuntimeError as e:
            print('skip', p.get('title'), e)
            continue
        entry['file'] = str(dst)
        items.append(entry)
        got += 1
        if got >= a.limit:
            break

    token = os.environ.get('MAPILLARY_TOKEN')
    if token and lat is not None:
        d = 0.0006
        try:
            data = net.get_json('https://graph.mapillary.com/images', {
                'access_token': token, 'fields': 'id,thumb_1024_url,captured_at,compass_angle,computed_geometry',
                'bbox': f'{lon - d},{lat - d},{lon + d},{lat + d}', 'limit': 60})
            n = 0
            for im in data.get('data', []):
                g = (im.get('computed_geometry') or {}).get('coordinates')
                if not g or not im.get('thumb_1024_url'):
                    continue
                dist, side = geo(lat, lon, g[1], g[0])
                look = math.degrees(math.atan2(lon - g[0], (lat - g[1]) / math.cos(lat * math.pi / 180))) % 360
                if abs((look - (im.get('compass_angle') or 0) + 180) % 360 - 180) > 35 or dist > 80:
                    continue
                dst = pdir / f'mapillary_{im["id"]}.jpg'
                save(im['thumb_1024_url'], dst)
                items.append({'type': 'photo', 'source': 'Mapillary', 'url': f'https://www.mapillary.com/app/?pKey={im["id"]}',
                              'license': 'CC BY-SA 4.0', 'author': 'Mapillary contributors', 'file': str(dst),
                              'date': str(im.get('captured_at')), 'distance_m': dist, 'sees_side': side, 'used_for': ''})
                n += 1
                if n >= 8:
                    break
        except RuntimeError as e:
            print('Mapillary failed:', e)
    elif not token:
        print('(Mapillary skipped: set MAPILLARY_TOKEN to use street-level photos)')
    index_path.write_text(json.dumps(items, ensure_ascii=False, indent=1))
    print(json.dumps([{k: i.get(k) for k in ('file', 'source', 'title', 'license', 'date', 'distance_m', 'sees_side')}
                      for i in items], ensure_ascii=False, indent=1))
    print(f'{len(items)} photos listed in {index_path}. Look at them, keep the useful ones in spec.evidence.')


if __name__ == '__main__':
    main()
