# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "shapely>=2.1"]
# ///
"""Render preview JPGs of any GLB with the built-in software renderer (no GPU, no browser).

  uv run render.py model.glb --out previews/ [--views hero,north,east,south,west,top] [--hero 200,30] [--size 1024x768]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb import render  # noqa: E402
from tb.mesh import read_glb  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('glb')
ap.add_argument('--out', default='previews')
ap.add_argument('--views', default='hero,north,east,south,west,top')
ap.add_argument('--hero', default='215,28', help='azimuth,elevation in degrees (azimuth: compass direction to the camera)')
ap.add_argument('--size', default='1024x768')
a = ap.parse_args()
_, arrs, cols = read_glb(Path(a.glb))
tris = render.from_glb_arrays(arrs)
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
W, H = map(int, a.size.split('x'))
hero = tuple(float(x) for x in a.hero.split(','))
for v in a.views.split(','):
    p = render.render(tris, cols, out / f'{v}.jpg', view=v, size=(W, H), hero=hero, label=f'{Path(a.glb).stem} - {v}')
    print(p)
