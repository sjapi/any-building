"""GLB check, plan drawing, viewer page and credits."""
import base64
import json
import math

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon

from .geo import compass, edges
from .mesh import read_glb


# ----------------------------------------------------------------------------------------------------------------------
def check_glb(path, max_tris=None, osm=None):
    """Structural and sanity checks; with osm.json also footprint, height and facing checks. Returns (ok, lines)."""
    lines, ok = [], True
    try:
        gltf, arrs, cols = read_glb(path)
    except Exception as e:
        return False, [f'FAIL cannot read GLB: {e}']
    if gltf.get('asset', {}).get('version') != '2.0':
        ok = False
        lines.append('FAIL asset.version is not 2.0')
    if gltf.get('textures') or gltf.get('images'):
        ok = False
        lines.append('FAIL the model has textures (the style is flat colours only)')
    allp = np.concatenate(list(arrs.values())) if arrs else np.zeros((0, 3))
    if not len(allp):
        return False, ['FAIL no triangles']
    if not np.isfinite(allp).all():
        ok = False
        lines.append('FAIL NaN or infinite vertex positions')
    tris = len(allp) // 3
    t = allp.reshape(-1, 3, 3)
    area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
    degenerate = int((area < 1e-8).sum())
    lo, hi = allp.min(0), allp.max(0)
    size = hi - lo
    if abs(lo[1]) > 0.05:
        lines.append(f'WARN lowest point is at y = {lo[1]:.2f} m, expected 0 (ground)')
    if size.max() > 1500 or size.max() < 1:
        ok = False
        lines.append(f'FAIL implausible size {size.round(1).tolist()} m')
    if degenerate:
        lines.append(f'WARN {degenerate} degenerate triangles')
    for m in cols:
        if m.startswith('m') and m[1:].isdigit():
            lines.append(f'WARN unnamed material {m}')
    if max_tris and tris > max_tris:
        lines.append(f'WARN {tris} triangles is over the budget of {max_tris}')
    kb = path.stat().st_size // 1024
    if kb > 4096:
        lines.append(f'WARN file is {kb} KB; a tiny building should stay under ~2 MB (fewer railings / balusters)')
    if osm:
        lines += _check_against_osm(t, area, lo, hi, osm)
    lines.insert(0, f'{"GLB OK" if ok else "GLB FAIL"}: {tris} triangles, {len(cols)} materials, '
                    f'{size[0]:.1f} x {size[2]:.1f} m footprint box, {size[1]:.1f} m high, {path.stat().st_size // 1024} KB')
    return ok, lines


def _check_against_osm(t, area, lo, hi, osm):
    """Compare the model (glTF axes: x east, y up, z south) with the OSM footprint and height."""
    from shapely.geometry import Point, Polygon
    out = []
    try:
        fp = Polygon(osm['target']['rings'][0], osm['target']['rings'][1:])
    except Exception:
        return out
    fx0, fy0, fx1, fy1 = fp.bounds
    mx0, mx1, my0, my1 = lo[0], hi[0], -hi[2], -lo[2]          # model bounds in east / north
    grow = max(fx0 - mx0, mx1 - fx1, fy0 - my0, my1 - fy1)
    shrink = max(mx0 - fx0, fx1 - mx1, my0 - fy0, fy1 - my1)
    if grow > 3.0:
        out.append(f'WARN the model reaches {grow:.1f} m beyond the OSM footprint box (balconies and cornices '
                   f'explain ~1.5 m; more means a misplaced part or extra)')
    if shrink > 2.0:
        out.append(f'WARN the model stops {shrink:.1f} m short of the OSM footprint box (a missing wing or a wrong '
                   f'footprint?)')
    h = osm.get('height') or {}
    sug = h.get('suggested_m')
    top = hi[1]
    if sug and h.get('source', '').startswith('osm'):
        if top < 0.8 * sug:
            out.append(f'WARN the model is {top:.1f} m tall but OSM suggests {sug:.1f} m ({h.get("source")})')
        elif top > 1.6 * sug + 4:
            out.append(f'WARN the model is {top:.1f} m tall, much more than OSM suggests ({sug:.1f} m, {h.get("source")})')
    # flipped faces: vertical triangles on the footprint outline whose normal points into the building
    nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    ln = np.linalg.norm(nrm, axis=1) + 1e-12
    nrm = nrm / ln[:, None]
    vert = (np.abs(nrm[:, 1]) < 0.05) & (area > 0.5)
    c = t.mean(1)
    ring = fp.exterior
    bad = checked = 0
    for i in np.nonzero(vert)[0][:4000]:
        e, n = c[i, 0], -c[i, 2]
        p = Point(e, n)
        if ring.distance(p) > 0.05:
            continue
        checked += 1
        ne, nn = nrm[i, 0], -nrm[i, 2]
        q = Point(e + 0.3 * ne, n + 0.3 * nn)
        if fp.contains(q):
            bad += 1
    if checked and bad / checked > 0.1:
        out.append(f'WARN {bad} of {checked} outer wall triangles face inwards (flipped winding; materials are '
                   f'double-sided, but fix the quad order)')
    return out


# ----------------------------------------------------------------------------------------------------------------------
def draw_plan(path, polys, osm=None, report=None, size=900):
    """Plan of the footprint(s) with edge numbers, street edges, neighbours and roads; north is up."""
    allp = [p for p in polys.values()]
    xs = [c[0] for p in allp for c in p.exterior.coords]
    ys = [c[1] for p in allp for c in p.exterior.coords]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.5 + 20
    s = size / span
    img = Image.new('RGB', (size, size), (246, 244, 238))
    d = ImageDraw.Draw(img)

    def px(x, y):
        return (size / 2 + (x - cx) * s, size / 2 - (y - cy) * s)
    if osm:
        for r in osm.get('roads', []):
            d.line([px(*p) for p in r['line']], fill=(200, 196, 188), width=max(2, int(6 * s)))
            if r.get('name') and len(r['line']) >= 2:
                mid = r['line'][len(r['line']) // 2]
                q = px(*mid)
                if 0 < q[0] < size and 0 < q[1] < size:
                    d.text(q, r['name'], fill=(130, 126, 118))
        for nb in osm.get('neighbours', []):
            d.polygon([px(*p) for p in nb['rings'][0]], fill=(222, 217, 208), outline=(170, 165, 155))
            c = Polygon(nb['rings'][0]).representative_point()
            d.text(px(c.x, c.y), f'{nb["height"]:.0f}m', fill=(140, 135, 128))
    for pid, poly in polys.items():
        d.polygon([px(*p) for p in poly.exterior.coords], fill=(236, 200, 182), outline=(120, 70, 55))
        for hole in poly.interiors:
            d.polygon([px(*p) for p in hole.coords], fill=(246, 244, 238), outline=(120, 70, 55))
    if report:
        for pr in report['parts']:
            poly = polys[pr['id']]
            for e, (a, b, n) in zip(pr['edges'], edges(poly)):
                col = (200, 40, 40) if e['street'] else ((90, 90, 90) if e['party'] < 0.5 else (60, 110, 200))
                d.line([px(*a), px(*b)], fill=col, width=4 if e['street'] else 2)
                m = ((a[0] + b[0]) / 2 + n[0] * 2.2, (a[1] + b[1]) / 2 + n[1] * 2.2)
                q = px(*m)
                d.text((q[0] - 6, q[1] - 6), f'{pr["id"][:6]}:{e["i"]}' if len(report['parts']) > 1 else str(e['i']), fill=col)
    d.line([(size - 40, 60), (size - 40, 20)], fill=(60, 60, 60), width=3)
    d.text((size - 44, 64), 'N', fill=(60, 60, 60))
    bar = 10 * s
    d.line([(20, size - 20), (20 + bar, size - 20)], fill=(60, 60, 60), width=3)
    d.text((20, size - 38), '10 m', fill=(60, 60, 60))
    d.text((20, 14), 'red = street edge, grey = other, blue = party wall (against a neighbour)', fill=(80, 80, 80))
    img.save(path, quality=90)


# ----------------------------------------------------------------------------------------------------------------------
VIEWER = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ - tiny-buildings</title>
<style>html,body{margin:0;height:100%;background:#eef1f3;font:14px system-ui,sans-serif;color:#333}
#c{width:100%;height:100%;display:block}#info{position:fixed;left:12px;bottom:10px;background:#fffc;padding:6px 10px;border-radius:8px;max-width:70%}
#info b{font-size:15px}#info small{color:#666}</style>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js",
"three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}</script></head>
<body><canvas id="c"></canvas><div id="info"><b>__TITLE__</b><br><small>__CREDITS__</small></div>
<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const SRC = __SRC__;
const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xdde8ee);
const camera = new THREE.PerspectiveCamera(35, 1, 0.5, 5000);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true; controls.maxPolarAngle = Math.PI * 0.495;
scene.add(new THREE.HemisphereLight(0xeef4ff, 0xb8ab95, 1.6));
const sun = new THREE.DirectionalLight(0xfff4e0, 2.4);
sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.03;
scene.add(sun); scene.add(sun.target);
const ground = new THREE.Mesh(new THREE.CircleGeometry(1, 64), new THREE.MeshLambertMaterial({ color: 0xd6d0c2 }));
ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
const url = SRC.startsWith('data:') ? SRC : new URL(SRC, location.href).href;
new GLTFLoader().load(url, (g) => {
  const m = g.scene; m.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  scene.add(m);
  const box = new THREE.Box3().setFromObject(m), size = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
  const r = size.length() / 2;
  ground.scale.setScalar(r * 4); ground.position.set(c.x, box.min.y - 0.02, c.z);
  sun.position.set(c.x - r * 1.2, c.y + r * 1.8, c.z + r * 1.6); sun.target.position.copy(c);
  const sc = sun.shadow.camera; sc.left = sc.bottom = -r * 1.5; sc.right = sc.top = r * 1.5; sc.near = 0.1; sc.far = r * 6; sc.updateProjectionMatrix();
  controls.target.copy(c); camera.position.set(c.x - r * 1.5, c.y + r * 0.9, c.z + r * 1.7); camera.far = r * 20; camera.updateProjectionMatrix();
}, undefined, (e) => { document.getElementById('info').innerHTML += '<br>Could not load the model: ' + e.message + ' (open this page over http, or rebuild it with the model embedded)'; });
function resize() { const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
addEventListener('resize', resize); resize();
renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
</script></body></html>
"""


def write_viewer(path, glb_path, title, credits_line, embed=True):
    if embed:
        src = 'data:model/gltf-binary;base64,' + base64.b64encode(glb_path.read_bytes()).decode()
    else:
        src = glb_path.name
    html = (VIEWER.replace('__TITLE__', _esc(title)).replace('__CREDITS__', _esc(credits_line))
            .replace('__SRC__', json.dumps(src)))
    path.write_text(html)


def _esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


# ----------------------------------------------------------------------------------------------------------------------
ESRI = ('Powered by Esri. Imagery: Esri, Maxar, Earthstar Geographics, and the GIS User Community '
        '(World Imagery basemap, used only as a visual reference while modelling; not included in the model)')


def credits(spec, osm, photos_index=None):
    """credits.json content. Evidence entries are completed (author, license, date, url) from evidence/photos.json
    when their url, title or file matches a fetched photo."""
    known = {}
    for p in photos_index or []:
        for k in ('url', 'title', 'file'):
            if p.get(k):
                known[p[k]] = p
    out = {'model': spec.get('name'), 'style': 'Tiny Yerevan look (https://tiny-yerevan.sjapi.tech)',
           'generator': 'tiny-buildings (MIT)', 'data': [], 'photos': [], 'imagery': [], 'other': []}
    if osm:
        out['data'].append({'source': 'OpenStreetMap', 'license': 'ODbL 1.0',
                            'attribution': '© OpenStreetMap contributors',
                            'url': f'https://www.openstreetmap.org/{osm["target"]["id"]}',
                            'note': 'Footprint, height and tags from OpenStreetMap. A model derived from them is a '
                                    'Produced Work: keep this attribution when you share it.'})
    for e in spec.get('evidence', []):
        kind = e.get('type', 'other')
        item = {k: v for k, v in e.items() if k != 'type'}
        src = next((known[item[k]] for k in ('url', 'title', 'file') if item.get(k) in known), None)
        if src:
            for k in ('author', 'license', 'date', 'url', 'title'):
                if src.get(k) and not item.get(k):
                    item[k] = src[k]
        if kind == 'photo':
            out['photos'].append(item)
        elif kind == 'imagery':
            if 'esri' in (e.get('source', '') + e.get('title', '')).lower():
                item.setdefault('attribution', ESRI)
            out['imagery'].append(item)
        else:
            out['other'].append(item)
    return out


def credits_line(cr):
    parts = []
    if cr['data']:
        parts.append('© OpenStreetMap contributors (ODbL)')
    for p in cr['photos'][:4]:
        who = p.get('author') or p.get('source') or 'photo'
        parts.append(f'photo: {who}' + (f' ({p["license"]})' if p.get('license') else ''))
    if any('esri' in json.dumps(i).lower() for i in cr['imagery']):
        parts.append('reference imagery: Powered by Esri')
    parts.append('style: Tiny Yerevan')
    return ' · '.join(parts)
