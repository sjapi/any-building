# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "shapely>=2.1"]
# ///
"""Check a GLB: readable glTF 2.0, no textures, finite positions, sits on the ground (min y = 0), plausible size,
triangle budget, file size; with osm.json (next to the GLB or --osm) also the footprint box, the height and
wall triangles facing inwards. Also runs the Khronos validator through gltf-transform when npx is available (--khronos).

  uv run validate_glb.py my-building/model.glb [--max-tris 25000] [--khronos]
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb.outputs import check_glb  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('glb')
ap.add_argument('--max-tris', type=int, default=25000)
ap.add_argument('--khronos', action='store_true')
ap.add_argument('--osm', help='osm.json to compare footprint and height with (default: next to the GLB)')
a = ap.parse_args()
import json  # noqa: E402
op = Path(a.osm) if a.osm else Path(a.glb).with_name('osm.json')
osm = json.loads(op.read_text()) if op.exists() else None
ok, lines = check_glb(Path(a.glb), a.max_tris, osm)
print('\n'.join(lines))
if a.khronos:
    if shutil.which('npx'):
        r = subprocess.run(['npx', '-y', '@gltf-transform/cli@4', 'validate', a.glb], capture_output=True, text=True, timeout=300)
        out = (r.stdout if r.returncode == 0 else r.stdout + r.stderr).strip()
        print(out[-3000:])
        if r.returncode != 0:
            ok = False
    else:
        print('npx not found: skipped the Khronos validator (install Node.js to use it)')
sys.exit(0 if ok else 1)
