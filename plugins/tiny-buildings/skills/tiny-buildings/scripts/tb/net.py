"""HTTP with an honest User-Agent, polite pacing and back-off on 429 / 5xx."""
import json
import sys
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

UA = 'tiny-buildings/0.1 (+https://github.com/sjapi/tiny-buildings)'
OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter',
            'https://overpass.kumi.systems/api/interpreter']
_last = {}

try:
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:  # pragma: no cover
    _CTX = ssl.create_default_context()


def _pace(host, gap):
    t = _last.get(host, 0)
    wait = gap - (time.time() - t)
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()


def get(url, data=None, headers=None, retries=5, timeout=90, gap=1.1):
    """GET (or POST when data is given) -> bytes. Raises RuntimeError with a readable message."""
    host = urllib.parse.urlparse(url).netloc
    h = {'User-Agent': UA}
    h.update(headers or {})
    body = urllib.parse.urlencode(data).encode() if isinstance(data, dict) else data
    last = None
    for attempt in range(retries):
        _pace(host, gap)
        try:
            req = urllib.request.Request(url, data=body, headers=h)
            with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = f'HTTP {e.code} from {host}'
            if e.code == 429 or e.code >= 500:
                wait = int(e.headers.get('Retry-After') or 0) or min(60, 4 * 2 ** attempt)
                print(f'  {last}, waiting {wait}s', file=sys.stderr, flush=True)
                time.sleep(wait)
                continue
            raise RuntimeError(f'{last}: {e.read()[:300].decode(errors="replace")}')
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = f'{host}: {getattr(e, "reason", e)}'
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f'gave up after {retries} tries ({last})')


def get_json(url, params=None, **kw):
    if params:
        url = url + ('&' if '?' in url else '?') + urllib.parse.urlencode(params)
    return json.loads(get(url, **kw))


def overpass(query):
    last = None
    for server in OVERPASS:
        try:
            raw = get(server, data={'data': query}, retries=3, timeout=180, gap=2.0)
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                raise RuntimeError('not JSON (server busy or query error): ' + raw[:200].decode(errors='replace'))
        except RuntimeError as e:
            last = e
            print(f'  overpass {server} failed: {e}', file=sys.stderr, flush=True)
    raise RuntimeError(f'every Overpass server failed: {last}')
