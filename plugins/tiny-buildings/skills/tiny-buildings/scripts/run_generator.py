# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1", "numpy", "pillow"]
# ///
"""Run a per-building generator (build_<slug>.py, written by the agent) with the tiny-buildings library on the
path, then the shared output stage: model.glb, checks, previews, viewer.html, credits.json, build_report.json.

  uv run run_generator.py my-building/build_my_building.py
  uv run run_generator.py my-building/build_my_building.py --views hero,south     # faster iterations
  uv run run_generator.py my-building/build_my_building.py --no-render

If the model is over its triangle budget, the generator is run again with less detail (m.lod 2 -> 1 -> 0).
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('generator')
ap.add_argument('--views', default=None, help='comma list of hero,north,east,south,west,top (default all)')
ap.add_argument('--no-render', action='store_true')
ap.add_argument('--no-embed', action='store_true', help='viewer.html loads model.glb next to it (needs http)')
ap.add_argument('--detail', choices=['high', 'medium', 'low'], default=None)
a = ap.parse_args()
gen = Path(a.generator).resolve()
if not gen.exists():
    sys.exit(f'no such generator: {gen}')
env = dict(os.environ)
env['PYTHONPATH'] = str(HERE) + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
env['TB_RUNNER'] = '1'
env['TB_EMBED'] = '0' if a.no_embed else '1'
env['TB_RENDER'] = '0' if a.no_render else '1'
if a.views is not None:
    env['TB_VIEWS'] = a.views
lod = {'high': 2, 'medium': 1, 'low': 0, None: 2}[a.detail]
while True:
    env['TB_LOD'] = str(lod)
    r = subprocess.run([sys.executable, str(gen)], cwd=gen.parent, env=env)
    if r.returncode == 3 and lod > 0:
        lod -= 1
        print(f'rerunning with detail level {lod}')
        continue
    sys.exit(r.returncode)
