# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1", "numpy", "pillow", "jsonschema"]
# ///
"""QUICK PATH for plain buildings: spec.json -> model.glb, previews, viewer.html, credits.json, build_report.json (all next to the spec).

  uv run build.py my-building/spec.json                 # everything
  uv run build.py my-building/spec.json --no-render     # model + report only (fast)
  uv run build.py my-building/spec.json --views hero,south
  uv run build.py my-building/spec.json --plan          # only the plan with edge numbers (for writing the spec)

Deterministic: the same spec and osm.json give the same GLB. If the model is over "max_triangles" (default 25000)
it is rebuilt at a lower detail level and the report says so.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb import builder  # noqa: E402
from tb.pipeline import VIEWS, write_outputs  # noqa: E402
from tb.validate import validate  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('spec')
    ap.add_argument('--no-render', action='store_true')
    ap.add_argument('--views', default=','.join(VIEWS))
    ap.add_argument('--plan', action='store_true', help='only draw previews/plan.jpg with the edge numbers')
    ap.add_argument('--size', default='1024x768')
    ap.add_argument('--no-embed', action='store_true', help='viewer.html loads model.glb next to it (needs http)')
    a = ap.parse_args()
    spec_path = Path(a.spec).resolve()
    d = spec_path.parent
    try:
        spec = json.loads(spec_path.read_text())
    except json.JSONDecodeError as e:
        sys.exit(f'spec.json is not valid JSON: {e}')
    errors, warnings = validate(spec, d)
    for w in warnings:
        print('WARN', w)
    if errors:
        print('\n'.join('ERROR ' + e for e in errors))
        sys.exit(f'{len(errors)} spec error(s); fix them and run again')
    t0 = time.time()
    budget = spec.get('max_triangles', 25000)
    lod0 = {'high': 2, 'medium': 1, 'low': 0}[spec.get('detail', 'high')]
    try:
        for lod in range(lod0, -1, -1):
            mesh, colours, report, polys = builder.build(spec, d, lod=lod)
            if report['triangles'] <= budget or lod == 0:
                break
            print(f'{report["triangles"]} triangles at detail {lod} is over {budget}; trying a lower detail')
    except builder.SpecError as e:
        sys.exit(f'ERROR {e}')
    osm = builder.load_osm(spec, d)
    W, H = map(int, a.size.split('x'))
    ok = write_outputs(d, spec, osm, mesh, colours, report, polys, views=a.views.split(','), embed=not a.no_embed,
                       render=not a.no_render, size=(W, H), plan_only=a.plan, t0=t0)
    if not ok:
        sys.exit(1)


if __name__ == '__main__':
    main()
