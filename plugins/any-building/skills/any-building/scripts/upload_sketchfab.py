# /// script
# requires-python = ">=3.10"
# dependencies = ["certifi"]
# ///
"""Upload a finished model folder to Sketchfab (Data API v3). Optional; only when the user asks for it.

  SKETCHFAB_TOKEN=... uv run upload_sketchfab.py charents-st-4 [--private] [--draft] [--license by] [--dry-run]

Reads <dir>/model.glb, credits.json and (if present) spec.json. The description carries every credit (OpenStreetMap ODbL, photo
authors and licenses, "Powered by Esri" when satellite imagery was used as a reference, a link to any-building).
Default license: CC BY 4.0 ("by"). The token is read from the SKETCHFAB_TOKEN environment variable only and is never
printed. --dry-run prints the request fields and sends nothing. The result (uid, URL) goes to <dir>/sketchfab.json.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb.net import UA, _CTX  # noqa: E402

API = 'https://api.sketchfab.com/v3'
LICENSES = {'by', 'by-sa', 'by-nd', 'by-nc', 'by-nc-sa', 'by-nc-nd', 'cc0'}


def describe(spec, cr):
    lines = [f'{spec["name"]}' + (f', {spec["city"]}' if spec.get('city') else '') + '.', '',
             'Made with any-building: an open-source AI skill that turns any real building into a 3D model from one '
             'sentence, like "make a 3D model of the Empire State Building". Works in Claude Code, Codex and OpenCode.',
             'Get it: https://github.com/sjapi/any-building', '']
    if spec.get('limits'):
        lines += [f'Limits: {spec["limits"]}', '']
    lines.append('Credits (photos and imagery were used only as visual reference, not as textures):')
    for d in cr.get('data', []):
        lines.append(f'- Footprint and height: {d["attribution"]} ({d["license"]}), {d.get("url", "")}')
    for p in cr.get('photos', []):
        who = p.get('author') or p.get('source')
        lines.append(f'- Reference photo: {p.get("title") or p.get("url") or "photo"} by {who}'
                     + (f' ({p["license"]})' if p.get('license') else ''))
    for i in cr.get('imagery', []):
        lines.append(f'- Reference imagery: {i.get("attribution") or i.get("source")}')
    out = '\n'.join(lines)
    dropped = 0
    while len(out) > 1024 and len(lines) > 6:  # Sketchfab caps descriptions at 1024 characters
        lines.pop(-2 if lines[-1].startswith('- Reference imagery') else -1)
        dropped += 1
        out = '\n'.join(lines + [f'- and {dropped} more reference photo(s), credited in credits.json next to the model'])
    return out[:1024]


def tags(spec):
    raw = ['any-building', 'lowpoly', 'architecture', 'building', 'stylized', 'ai', 'claude-code', spec.get('city', ''), spec.get('grammar', '')]
    out = []
    for t in raw:
        t = re.sub(r'[^a-z0-9-]+', '-', str(t).lower()).strip('-')[:48]
        if t and t not in out:
            out.append(t)
    return out[:42]


def call(token, method, path, fields=None, file=None, retries=5):
    url = path if path.startswith('http') else API + path
    for attempt in range(retries):
        headers = {'Authorization': f'Token {token}', 'User-Agent': UA}
        body = None
        if fields is not None or file is not None:
            b = uuid.uuid4().hex
            parts = []
            for k, v in (fields or {}).items():
                for item in (v if isinstance(v, list) else [v]):
                    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{item}\r\n'.encode())
            if file:
                parts.append(f'--{b}\r\nContent-Disposition: form-data; name="modelFile"; filename="{file.name}"\r\n'
                             f'Content-Type: model/gltf-binary\r\n\r\n'.encode() + file.read_bytes() + b'\r\n')
            body = b''.join(parts) + f'--{b}--\r\n'.encode()
            headers['Content-Type'] = f'multipart/form-data; boundary={b}'
        try:
            req = urllib.request.Request(url, body, headers, method=method)
            with urllib.request.urlopen(req, timeout=300, context=_CTX) as r:
                text = r.read().decode()
                return r.status, (json.loads(text) if text.strip() else {})
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors='replace')
            if e.code == 429 or e.code >= 500:
                wait = int(e.headers.get('Retry-After') or 0) or 15 * 2 ** attempt
                print(f'  HTTP {e.code}, waiting {wait}s')
                time.sleep(wait)
                continue
            return e.code, text[:400]
        except urllib.error.URLError as e:
            print(f'  network: {e.reason}, retrying')
            time.sleep(10 * (attempt + 1))
    return None, 'gave up after retries'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('dir')
    ap.add_argument('--name')
    ap.add_argument('--license', default='by')
    ap.add_argument('--private', action='store_true', help='private model (needs a paid Sketchfab plan)')
    ap.add_argument('--draft', action='store_true', help='upload unpublished (isPublished false)')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    d = Path(a.dir)
    glb = d / 'model.glb'
    if not glb.exists():
        sys.exit(f'{glb} not found: run build.py first')
    cr = json.loads((d / 'credits.json').read_text()) if (d / 'credits.json').exists() else {}
    spec = json.loads((d / 'spec.json').read_text()) if (d / 'spec.json').exists() else {}
    spec.setdefault('name', a.name or cr.get('model') or d.name)
    if a.license not in LICENSES:
        sys.exit(f'--license must be one of {sorted(LICENSES)}')
    fields = {'name': (a.name or spec['name'])[:48], 'description': describe(spec, cr), 'tags': tags(spec),
              'categories': ['architecture'], 'license': a.license, 'isInspectable': 'true',
              'isPublished': 'false' if a.draft else 'true'}
    if a.private:
        fields['private'] = 'true'
    if a.dry_run:
        print(json.dumps({**fields, 'file': f'{glb} ({glb.stat().st_size // 1024} KB)'}, ensure_ascii=False, indent=1))
        print('dry run: nothing was sent')
        return
    token = os.environ.get('SKETCHFAB_TOKEN', '').strip()
    if not token:
        sys.exit('SKETCHFAB_TOKEN is not set. Get a token at https://sketchfab.com/settings/password (API token) '
                 'and run: SKETCHFAB_TOKEN=... uv run upload_sketchfab.py ' + str(d))
    print(f'uploading {glb.name} ({glb.stat().st_size // 1024} KB) as "{fields["name"]}"')
    status, data = call(token, 'POST', '/models', fields, glb)
    if status != 201 or not isinstance(data, dict):
        sys.exit(f'upload failed: HTTP {status} {data}')
    uid = data['uid']
    result = {'uid': uid, 'url': f'https://sketchfab.com/3d-models/{uid}', 'license': a.license, 'state': 'uploaded'}
    (d / 'sketchfab.json').write_text(json.dumps(result, indent=1))
    for _ in range(60):
        time.sleep(10)
        status, info = call(token, 'GET', f'/models/{uid}')
        state = ((info or {}).get('status') or {}).get('processing') if isinstance(info, dict) else None
        if state and state.upper() in ('SUCCEEDED', 'FAILED'):
            result['state'] = state.upper()
            result['url'] = info.get('viewerUrl') or result['url']
            break
    (d / 'sketchfab.json').write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    main()
