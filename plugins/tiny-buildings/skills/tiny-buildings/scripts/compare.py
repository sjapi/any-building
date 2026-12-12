# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "shapely>=2.1"]
# ///
"""Side-by-side of a model render and a reference, for the look-and-fix loop.

  uv run compare.py my-building                          # top render | satellite (from fetch_imagery.py)
  uv run compare.py my-building --photo my-building/evidence/photos/commons_123.jpg --hero 200,12
  uv run compare.py my-building --photo IMG.jpg --view south

The camera for a photo: --hero azimuth,elevation (compass direction from the building to the photographer;
photos.json gives 'sees_side' when the photo has a position), or one of the ortho views. The result goes to the
system temp folder (it may contain Esri imagery, which must not be stored with the model); the path is printed.
"""
import argparse
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb import render as R  # noqa: E402
from tb.mesh import read_glb  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('dir')
ap.add_argument('--photo', help='a reference photo (default: the satellite image from fetch_imagery.py)')
ap.add_argument('--view', default=None, help='hero | north | east | south | west | top')
ap.add_argument('--hero', default=None, help='azimuth,elevation for the hero camera')
a = ap.parse_args()
d = Path(a.dir).resolve()
glb = d / 'model.glb'
if not glb.exists():
    sys.exit(f'{glb} not found: build the model first')
tmp = Path(tempfile.gettempdir()) / 'tiny-buildings' / d.name
if a.photo:
    ref = Path(a.photo)
    view = a.view or ('hero' if a.hero else 'south')
else:
    ref = tmp / 'satellite.jpg'
    view = a.view or 'top'
    if not ref.exists():
        sys.exit(f'no satellite image at {ref}: run fetch_imagery.py --dir {a.dir} first, or pass --photo')
gltf, arrs, cols = read_glb(glb)
tris = R.from_glb_arrays(arrs)
hero = tuple(float(v) for v in a.hero.split(',')) if a.hero else (200, 28)
tmp.mkdir(parents=True, exist_ok=True)
out_r = tmp / f'compare_render_{view}.jpg'
R.render(tris, cols, out_r, view=view, size=(900, 700), label=f'model - {view}', hero=hero)
A = Image.open(out_r).convert('RGB')
B = Image.open(ref).convert('RGB')
B.thumbnail((900, 700))
H = max(A.height, B.height)
o = Image.new('RGB', (A.width + B.width + 10, H + 24), 'white')
o.paste(A, (0, 0))
o.paste(B, (A.width + 10, 0))
ImageDraw.Draw(o).text((A.width + 14, H + 6), f'reference: {ref.name}', fill=(60, 60, 60))
out = tmp / f'compare_{view}.jpg'
o.save(out, quality=88)
print(out)
