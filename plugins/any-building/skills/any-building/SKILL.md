---
name: any-building
description: Builds a stylized low-poly 3D model (GLB) of a real building or landmark from OpenStreetMap, photos and satellite reference, in the Tiny Yerevan look. Use it whenever someone asks to make, model or recreate a building in 3D - "make a 3D model of <building> in <city>", an address, coordinates, an OSM or Google Maps link, or their own photos - for houses, apartment blocks, Soviet khrushchyovkas, Stalinist and Haussmann facades, offices, towers, churches, theatres and odd city landmarks anywhere. Produces model.glb, preview renders, a local 3D viewer page and credits, with an optional Sketchfab upload.
license: MIT
compatibility: Works in any agent that runs shell commands and can view images (Claude Code, Codex, OpenCode). Needs uv (Python 3.10+ is fetched by uv) and internet access to OpenStreetMap (Nominatim, Overpass), Wikimedia Commons and Esri World Imagery. Node.js/npx is optional (Khronos glTF validator). No GPU or browser needed.
metadata:
  version: "0.1.0"
  author: sjapi
  style: Tiny Yerevan (https://tiny-yerevan.sjapi.tech)
---

# any-building

Turn "make a 3D model of X in Y" into a crisp low-poly GLB in the Tiny Yerevan look: flat colours per material, no
textures, real window reveals, frames, sills, cornices, balconies, a roof that copies the real one, every side
closed and dressed.

**How the work is split** (three levels of freedom):

1. **Fixed scripts** - never rewrite them: resolve and fetch OSM, fetch photos, satellite reference, GLB writer,
   checks, renders, viewer, credits, Sketchfab upload. They handle rate limits and attribution.
2. **The library** `tb.api` - documented primitives you compose: footprints, wall planes, window grids with
   reveals, arcades, portals, balconies, cornices, columns, roofs (hipped, mansard, gable, flat, domes, drums),
   terraces, curtain walls, and `Model.part()` which dresses a whole volume from presets.
3. **Your generator** `<slug>/build_<slug>.py` - written fresh for each building: it imports the library and adds
   bespoke geometry wherever the building is unusual (round halls, odd roofs, arches, courtyards, towers).

`<skill>` means the folder holding this SKILL.md (all paths below are relative to it; use its absolute path). Run
scripts with `uv run <skill>/scripts/NAME.py` from the user's working folder; each building gets `./<slug>/`. This works
in any agent that can run shell commands and view images (Claude Code, Codex, OpenCode, ...).

**Network:** the scripts need the internet (OpenStreetMap, Wikimedia Commons, Esri, and PyPI for `uv`). If every
request fails with a DNS / connection error at once, the agent's sandbox is blocking the network (Codex blocks it by
default): tell the user how to allow it (Codex: `codex -c 'sandbox_workspace_write.network_access=true'`, or
`network_access = true` under `[sandbox_workspace_write]` in `~/.codex/config.toml`) and stop. If `uv` cannot write its
cache outside the workspace, set `UV_CACHE_DIR=./.uv-cache`.

## What the user gets

```
<slug>/model.glb           Y up, metres, origin at the OSM footprint centroid, ground at y = 0, named flat materials
<slug>/previews/*.jpg      hero, north, east, south, west, top, plan (edge numbers)
<slug>/viewer.html         orbit viewer (GLB embedded, opens from disk)
<slug>/build_<slug>.py     the generator - edit and rerun any time
<slug>/credits.json        OSM ODbL attribution, every photo's source + licence, imagery credit
<slug>/osm.json, evidence/ inputs (OSM extract, fetched photos, plan)
```

## Workflow checklist

Copy this checklist into your todo list and tick it off.

- [ ] 0. `bash <skill>/scripts/check_env.sh` once per machine. If uv is missing, show the install command and stop.
- [ ] 1. **Resolve**: `uv run <skill>/scripts/resolve.py "<name or address, city>"` (also `"lat, lon"`, an
      openstreetmap.org link, a full Google Maps URL - only its numbers are read). Take the candidate that
      `contains_point` or matches the address; if two are plausible or none, ask the user. Pick a short slug.
- [ ] 2. **Fetch OSM**: `uv run <skill>/scripts/fetch_osm.py way/ID --dir <slug>` (or `relation/ID`). Read the
      height, levels, roof tags, `parts` (building:part ways - often the tall core of a landmark) and the edge table;
      look at `<slug>/evidence/plan.jpg`.
- [ ] 3. **Evidence** (most trusted first):
      - the user's photos / links: `fetch_photos.py --dir <slug> --file a.jpg --url https://...`
      - Wikimedia Commons: `fetch_photos.py --dir <slug> --search "<name> <city>"` (geosearch is automatic and often
        returns interiors - search by name too; prefer recent photos)
      - satellite: `fetch_imagery.py --dir <slug>` - prints temp paths: plain, with the numbered outline, and **with a
        5 m grid in local metres** (read positions of courtyards, wings, domes off it) + measured roof colours.
      - your own web search (architect, year, floors) if you have a search tool.
      **Look at every useful image.** Tall buildings lean in satellite images: trust OSM outlines over roof
      positions in the image.
- [ ] 4. **Massing notes** (5-15 lines in your reply or a comment at the top of the generator): volumes and their
      heights, what each wall looks like (rows, axes, openings), roof, colours with their source, what is unknown.
- [ ] 5. **Write the generator** `<slug>/build_<slug>.py` (template below). Read `references/primitives-api.md`;
      study the example in `examples/` closest to your building - **study, don't copy**. Plain building? `m.part()`
      with presets may be all you need; odd building? write the geometry.
- [ ] 6. **Run**: `uv run <skill>/scripts/run_generator.py <slug>/build_<slug>.py` - runs it with the library on the
      path, writes the GLB, runs the checks, renders, writes the viewer and credits. `--views hero,south` for fast
      iterations. Over the triangle budget it reruns your generator with less detail (`m.lod` 2 -> 1 -> 0).
- [ ] 7. **Validate**: read the `GLB OK / FAIL` line and every WARN (footprint box vs OSM, height vs OSM, inward
      faces, degenerate triangles, budget, file size). Fix FAILs; fix or explain WARNs.
- [ ] 8. **Compare and fix** (loop below), at most 4 runs after the first.
- [ ] 9. **Deliver**: show the hero render and one side view, give paths, say what is evidence and what is a guess
      (`limits`), how to open the viewer.
- [ ] 10. **Sketchfab** only if the user asks: `references/sketchfab.md` (dry run first, upload after they confirm).

## Generator template

```python
"""<Name>, <City>. Evidence: OSM way/..., photos ..., Esri imagery (...)."""
from tb.api import *

m = Model(__file__, '<Name>', city='<City>',
          colors={'wall': '#d8cdb8', 'roof': '#878e92', 'trim': '#e4dbc9', 'frame': '#efece4'},   # from evidence
          evidence=[{'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:....jpg', 'used_for': '...'},
                    {'type': 'imagery', 'source': 'Esri World Imagery', 'used_for': 'roof colour'}],
          limits='what is guessed')
fp = m.footprint('osm')                          # shapely Polygon in local metres, CCW, courtyards as holes

# quick path: a whole dressed volume from presets (same keys as spec.json parts)
main = m.part(fp, id='main', floors=5, ground_floor_height=4.0, floor_height=3.2,
              street={'ground': {'style': 'shops'}}, roof={'type': 'hipped', 'pitch': 22})
info = m.build_parts()[main]                     # eaves, levels, edges (street/party), bay centres per edge

# bespoke: any wall plane, any shape
for e in m.edges(fp):                            # {'i', 'a', 'b', 'n', 'len', 'faces', 'street'}
    F = m.wall(e['a'], e['b'], e['n'], z0=info['eaves'])
    ...                                          # window_grid, arch_row, column, cornice, balcony ...
m.save()
```

Rules for generators:
- Numbers come from evidence (OSM, the satellite grid, photos); name the source in a comment.
- Work in local metres; read positions off `satellite_grid.jpg`; fit curves with `fit_circle()` on OSM vertices.
- Every wall a viewer can see gets openings and a top (cornice, parapet or eave); party walls stay blank but closed.
- Use colour roles (`wall`, `trim`, `roof`, `frame`, `glass`...) or add one with `m.color('gold', '#c9a64a')`.
- After `subtract` / `clip` the outer walls keep their edge numbers and courtyard walls come after them; still,
  prefer selecting walls by `faces`, `len` or position over hard-coded indices.
- Scale detail with `m.lod` (2 high, 1 medium, 0 low): fewer modillions, simpler columns, no transoms.
- A plain top-to-bottom script: no network, no randomness, no file writes besides `m.save()`.

## Compare-and-fix loop

After each run open `previews/hero.jpg`, the side that matches your best photo and `top.jpg`, plus side-by-sides:
`uv run <skill>/scripts/compare.py <slug>` (top render | satellite) and
`compare.py <slug> --photo <slug>/evidence/photos/X.jpg --hero AZ,EL` (render from the photo's direction).
Fix in this order, only what is wrong:

1. Massing: footprint, volumes, heights, setbacks, roof shape and pitch.
2. Rhythm of the main fronts: number of window axes (count them in a photo), ground floor, balconies, cornice.
3. Colours: wall, roof, trim, frames against photos (not memory of the city).
4. Unseen sides: plain and consistent with the seen ones.

Stop when someone who knows the building would recognise it, or after 4 runs - then list what still differs.
Do not chase signs, AC units or sculpture. Exotic free-form buildings: simplified massing, said plainly.

## Style rules (Tiny Yerevan look)

- Satellite and photos are the truth. **Invent nothing**: no extra floors, wings, arches, balconies, domes or
  chimneys without evidence. Missing colour evidence: a plausible neutral, stated as a guess.
- Flat colours, no textures, no gradients, no logos or readable signs.
- Real depth: windows are holes with 0.2-0.3 m reveals, frames, sills; cornices 0.5-1.2 m; balconies 0.7-1.3 m.
- All sides closed and dressed; the model sits on y = 0.
- Budget 3k-25k triangles (default `max_triangles` 25000); small houses 1-3k.
- Proportions, colours, budgets in detail: `references/style-guide.md`.

## Quick path without a generator

For plain buildings a `spec.json` (presets only) is enough: `uv run <skill>/scripts/build.py <slug>/spec.json`
(check it first with `validate_spec.py`). Format: `references/spec-format.md`; examples:
`assets/examples/*.spec.json`. The same keys work in `m.part()`, so you can start with presets and move to a
generator when the building needs more.

## What the user can provide (ask only if needed)

Address, name, coordinates, OSM link or full Google Maps link; their own photos (best evidence); hints like
"9 floors", "green roof", "arch to the courtyard". User hints override OSM tags; if a hint contradicts a photo, ask.

## Licensing and credits (must follow)

- OSM data is ODbL: every model keeps "(c) OpenStreetMap contributors" (credits.json, viewer and GLB carry it).
- Photos are used by eye only, never as textures; list each photo you relied on in `evidence` (author and licence
  are filled in from photos.json). User photos: "provided by the user".
- Esri World Imagery is a visual reference only, kept in the temp folder, never copied into the model folder, a
  repo or the model; credit "Powered by Esri".
- Never use Google imagery, Google 3D tiles, Street View or Yandex - not even to look.
- Details: `references/evidence-and-licensing.md`.

## Honest limits (tell the user when they apply)

- Unseen sides are plausible, not documented. Sculpture, signs and fine ornament are simplified.
- Curves are polygons (OSM segments or `circle(..., sides)`); no terrain - flat ground at y = 0.
- Positions read off the satellite grid are good to about 1 m; heights without OSM tags or photos are estimates.

## More

- `references/primitives-api.md` - every library function with its signature and a one-line example
- `examples/build_kyiv_khrushchyovka.py` (simple block from primitives), `examples/build_paris_haussmann.py`
  (presets + bespoke courtyard and firewall mansard), `examples/build_yerevan_opera.py` (odd landmark: round halls,
  colonnades, central block) - study, don't copy
- `references/style-guide.md`, `references/evidence-and-licensing.md`, `references/troubleshooting.md`,
  `references/sketchfab.md`, `references/spec-format.md`
- `assets/palette.json` - named starting colours (always check against photos)
- `scripts/render.py`, `scripts/make_viewer.py`, `scripts/validate_glb.py`, `scripts/compare.py` - standalone tools
