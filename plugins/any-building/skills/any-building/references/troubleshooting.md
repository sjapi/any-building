# Troubleshooting

## Contents
- Generators
- Setup
- Finding the building
- Footprint and edges
- Roofs
- Triangle budget and file size
- Renders and viewer

## Generators

- `ModuleNotFoundError: tb` - run the generator through `run_generator.py`, not with plain python.
- A traceback from your generator - fix the code; the runner shows the line. Common: a footprint cut produced a
  MultiPolygon (take the largest `max(p.geoms, key=lambda g: g.area)` or treat pieces separately); a new colour role
  without a colour (`m.color(...)`).
- Edge numbers moved after a boolean cut - `subtract`/`clip` keep the outer numbering when the first vertex survives;
  otherwise select walls by `faces`, `len` or position.
- "OVER BUDGET ... rerunning" - normal: the generator runs again at a lower `m.lod`. If even lod 0 is over, use fewer
  window axes on long side walls, fewer columns, `modillion_pitch=1.2`, or raise `max_triangles` for big landmarks.
- Wall triangles facing inwards (WARN) - a Face built with the normal pointing in, or quads ordered clockwise.
- Something floats or sinks - z of extras on roofs: use the `zf(x, y)` returned by the roof functions.

## Setup

- `uv: command not found` - run `bash <skill>/scripts/check_env.sh`; it prints the install command.
- First run is slow - uv downloads Python and numpy/shapely/pillow once, then caches them.
- `ModuleNotFoundError` when running a script with plain `python` - always use `uv run`; the dependencies are
  declared inside each script (PEP 723).
- Corporate proxy / no internet - the OSM, photo and imagery steps need the network; the build itself works offline
  once osm.json exists (or with hand-written footprints: `rect`, `ring`, `circle`).

## Finding the building

- Nominatim finds nothing - try the local-language name, the street in the local script, "street number, city",
  or ask for coordinates. Short Google links (goo.gl / maps.app) cannot be read: ask for the full link or numbers.
- The point is on the street, not inside a building - resolve.py lists the nearest buildings; pick by address/levels.
- Overpass `HTTP 429` / `502` / "not JSON" - public servers are busy; the scripts back off and try other servers.
  Wait a minute and rerun. Never loop fast.
- A relation (multipolygon) building - use `relation/ID`; courtyards become holes.
- The building is split into many OSM ways (one per section) - fetch the main one, then add the others as parts with
  `"footprint": "osm:way/ID"` (they are in osm.json `neighbours`), or use `{"ref": "osm"}` plus extra `ring` parts.

## Footprint and edges

- Edge numbers: `build.py --plan` redraws `previews/plan.jpg`; the console table lists length, facing, street name.
- A street wall is not detected (road mapped far away, or a square) - set `"street_edges": [..]` on the part.
- A wall is blank but should have windows - it is treated as a party wall (a neighbour touches it). Set
  `"party_walls": "windows"` on the part, or check `neighbours` in osm.json (canopies, kiosks and roofs are ignored).
- The satellite outline is offset - tall buildings lean in imagery; `fetch_imagery.py --shift dx,dy` moves the drawn
  outline for comparison. Trust the OSM footprint for the model.
- Tiny jogs make ugly short walls - `"simplify": 0.6` on the part.

## Roofs

- "straight-skeleton approximation failed" - the build falls back to a sampled roof (slightly softer ridges). Usually
  caused by a self-touching footprint; try `"simplify": 0.5`.
- A false valley where two parts meet - parts join their roof only when type, eave height and pitch are equal; make
  them equal, or set `"join": false` on purpose.
- Mansard looks like a hip - raise `lower_pitch` (65-75) and set `height` 3-4 m.
- Party-wall sides slope like the street sides: in a generator use `roof={'type': 'custom'}` on the part and
  `m.roof_hipped / roof_mansard(..., firewalls=[party edge indices])`.

## Triangle budget and file size

- "over the budget" - the build lowers detail automatically. Or raise `bay_width` on long side walls, remove
  balconies that the photos do not show, set `detail: medium`, or raise `max_triangles` (up to 200k) if the user wants.
- viewer.html is big - it embeds the GLB (base64, +33%). `build.py --no-embed` makes it load model.glb from the same
  folder instead (then serve the folder: `python3 -m http.server`).

## Renders and viewer

- Previews are rendered by a built-in software renderer (no GPU). A view is 2-6 s.
- The hero camera looks at the main street corner. Set `"camera": {"hero_azimuth": 200, "hero_elevation": 35}` to
  match a reference photo or aerial.
- viewer.html shows nothing - it needs internet for three.js from cdn.jsdelivr.net; check the browser console. With
  `--no-embed` it needs to be served over http.
- `validate_glb.py --khronos` runs the official Khronos validator through `npx @gltf-transform/cli` (needs Node.js).

- Every Overpass server busy (HTTP 429/504): `fetch_osm.py` falls back to the main OpenStreetMap API by itself (the building from `/full`, surroundings from a small `/map` box). Just rerun it; no need to wait or edit scripts.
