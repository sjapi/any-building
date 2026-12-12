"""Shared output stage for build.py (spec path) and generators (tb.api.Model.save)."""
import json
import math
import time
from pathlib import Path

import numpy as np

from . import outputs
from .mesh import write_glb

VIEWS = ['hero', 'north', 'east', 'south', 'west', 'top']


def hero_camera(spec, report):
    """Default hero view: between the two main street walls at a corner, else 35 degrees off the longest street wall."""
    cam = spec.get('camera') or {}
    el = cam.get('hero_elevation', 28)
    if 'hero_azimuth' in cam:
        return cam['hero_azimuth'], el
    es = [e for pr in report.get('parts', []) for e in pr['edges']]
    if not es:
        return 200, el
    st = sorted([e for e in es if e['street']] or es, key=lambda e: -e['len'])
    a = st[0]
    b = next((e for e in st[1:] if e['len'] > 0.3 * a['len'] and
              a['normal'][0] * e['normal'][0] + a['normal'][1] * e['normal'][1] < 0.3), None)
    if b is not None:
        n = (a['normal'][0] + b['normal'][0], a['normal'][1] + b['normal'][1])
        return math.degrees(math.atan2(n[0], n[1])) % 360, el
    az = math.degrees(math.atan2(a['normal'][0], a['normal'][1]))
    return (az - 35) % 360, el


def print_edges(report):
    for pr in report.get('parts', []):
        if pr.get('floors') is None:
            print(f'footprint {pr["id"]} (bespoke model):')
        else:
            print(f'part {pr["id"]}: {pr["floors"]} floors, walls {pr["wall_height"]} m, top {pr.get("top")} m')
        for e in pr['edges']:
            tag = 'STREET' + (f' ({e["road"]})' if e.get('road') else '') if e['street'] else ('party' if e['party'] > 0.5 else 'side')
            print(f'  edge {e["i"]:>2}: {e["len"]:6.1f} m faces {e["faces"]:<2} {tag:<34} bays {e["bays"]}')


def write_outputs(d, spec, osm, mesh, colours, report, polys, views=None, embed=True, render=True, size=(1024, 768),
                  plan_only=False, t0=None):
    """model.glb + checks + previews + viewer.html + credits.json + build_report.json into folder d.
    Returns True when the GLB check passed."""
    t0 = t0 or time.time()
    d = Path(d)
    (d / 'previews').mkdir(exist_ok=True)
    if polys:
        outputs.draw_plan(d / 'previews' / 'plan.jpg', polys, osm, report)
    if plan_only:
        print_edges(report)
        print('wrote', d / 'previews' / 'plan.jpg')
        return True
    pj = d / 'evidence' / 'photos.json'
    cr = outputs.credits(spec, osm, json.loads(pj.read_text()) if pj.exists() else None)
    glb = d / 'model.glb'
    write_glb(glb, mesh.tris, colours, name=spec['name'],
              copyright_text='Model: tiny-buildings, CC BY 4.0 suggested. ' + outputs.credits_line(cr))
    budget = spec.get('max_triangles') or 25000
    ok, lines = outputs.check_glb(glb, budget, osm)
    report['glb_check'] = lines
    report['detail_used'] = {2: 'high', 1: 'medium', 0: 'low'}.get(report.get('lod'), 'custom')
    (d / 'credits.json').write_text(json.dumps(cr, ensure_ascii=False, indent=1))
    outputs.write_viewer(d / 'viewer.html', glb, spec['name'], outputs.credits_line(cr), embed=embed)
    rendered = []
    if render:
        from . import render as R
        tris = {m: np.array(v).reshape(-1, 3, 3) for m, v in mesh.tris.items()}
        hero = hero_camera(spec, report)
        for v in (VIEWS if views is None else [x for x in views if x]):
            p = d / 'previews' / f'{v}.jpg'
            R.render(tris, colours, p, view=v, size=size, label=f'{spec["name"]} - {v}', hero=hero)
            rendered.append(str(p))
    report['previews'] = [str(Path(r).relative_to(d)) for r in rendered]
    report['seconds'] = round(time.time() - t0, 1)
    (d / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print_edges(report)
    print('\n'.join(lines))
    print('materials (triangles): ' + ', '.join(f'{m} {n}' for m, n in list(report.get('materials', {}).items())[:14]))
    print('wrote', glb, d / 'viewer.html', d / 'credits.json', *rendered, sep='\n  ')
    return ok
