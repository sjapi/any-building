# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1", "numpy", "pillow"]
# ///
"""Write a self-contained viewer.html for a GLB (three.js from a CDN, orbit controls, the GLB embedded as base64 so
the page opens from disk). --external loads the GLB next to the page instead (smaller; needs a web server).

  uv run make_viewer.py my-building/model.glb [--title "Charents St 4"] [--credits "..."] [--external]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb.outputs import credits_line, write_viewer  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('glb')
ap.add_argument('--title')
ap.add_argument('--credits')
ap.add_argument('--external', action='store_true')
ap.add_argument('--out')
a = ap.parse_args()
glb = Path(a.glb).resolve()
cr = glb.parent / 'credits.json'
line = a.credits or (credits_line(json.loads(cr.read_text())) if cr.exists() else '')
out = Path(a.out) if a.out else glb.parent / 'viewer.html'
write_viewer(out, glb, a.title or glb.parent.name, line, embed=not a.external)
print(out)
