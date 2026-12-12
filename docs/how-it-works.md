# How it works

It is an [Agent Skill](https://agentskills.io) packaged as a Claude Code plugin, built in three layers:

1. **Fixed scripts** do the plumbing: OpenStreetMap lookup and extract (rate limits, attribution), photo and
   satellite evidence, GLB writer, checks against the OSM footprint and height, renders, viewer, credits, upload.
2. **A primitives library** (`tb.api`): footprints, wall planes, window grids with real reveals, arcades, portals,
   balconies, cornices, columns, hipped / mansard / gable roofs over any footprint, domes, drums, terraces, curtain
   walls, plus preset-dressed volumes.
3. **A generator per building** (`build_<slug>.py`) that the agent writes after looking at the evidence: presets
   where the building is plain, bespoke geometry where it is not (round halls, courtyards, firewalls, odd roofs).
   It renders, compares with photos and the satellite, and fixes (at most four rounds).

Plain buildings can skip the generator: a short `spec.json` and `build.py` (presets only).

- Works anywhere OpenStreetMap has the building: classic city blocks, Stalinist and Haussmann facades, Soviet panel
  and brick blocks, glass offices, towers, houses, churches, theatres. Free-form architecture becomes simplified
  massing.
- Flat colours, no textures, real window reveals, frames, sills, cornices, balconies, dormers; roofs follow any
  footprint (hipped, mansard, gable, flat, dome, onion, cone).
- You can give an address, coordinates, an OSM or Google Maps link, your own photos (files or URLs) and hints like
  "9 floors, green roof, arch to the courtyard".


## Scripts

```
resolve.py         name / address / coordinates / link -> OSM building candidates   (Nominatim, Overpass)
fetch_osm.py       footprint, levels, roof tags, building parts, neighbours, roads -> osm.json + plan
fetch_photos.py    user photos and links, Wikimedia Commons, Mapillary (with a token) -> evidence/
fetch_imagery.py   Esri World Imagery for the agent's eyes only (temp folder): plain, outlined, 5 m grid; roof colours
  (agent writes build_<slug>.py with tb.api)
run_generator.py   runs it -> model.glb + checks + previews + viewer.html + credits.json (lower detail if over budget)
compare.py         render | satellite or render | photo, side by side
build.py           quick path: spec.json with presets only
upload_sketchfab.py  optional
```


## Output files

Output in your working folder:

```
<slug>/model.glb        Y up, metres, origin at the footprint centre, ground at y = 0
<slug>/previews/*.jpg   hero, north, east, south, west, top, plan
<slug>/viewer.html      orbit viewer (three.js from a CDN, model embedded)
<slug>/build_<slug>.py  the generator; edit and rerun: uv run .../scripts/run_generator.py <slug>/build_<slug>.py
<slug>/credits.json     OSM attribution, photo sources and licences, imagery credit
```

Optional Sketchfab upload (`SKETCHFAB_TOKEN` in the environment, dry run first) - see
`plugins/tiny-buildings/skills/tiny-buildings/references/sketchfab.md`.


## Examples in detail

`examples/` has three end-to-end results made the way the skill instructs (generator, OSM extract, GLB, previews,
viewer, credits). The same generators ship inside the skill as study material. Their viewer pages load `model.glb`
next to them, so serve the folder: `python3 -m http.server -d examples` and open
`http://localhost:8000/yerevan-opera/viewer.html`.

| | building | approach | triangles |
|---|---|---|---|
| `yerevan-opera` | Opera and Ballet Theatre, Yerevan (Tamanian) - two round halls, colonnades, tall core | odd landmark: fitted circles, bespoke drums and colonnades | 21k |
| `kyiv-khrushchyovka` | Ushynskoho St 5, Kyiv - a brick khrushchyovka | simple block from primitives: stairwell windows, balconies, hipped roof | 12k |
| `paris-haussmann` | Boulevard Haussmann x Rue Laffitte, Paris - a Haussmann corner | presets for the facades + bespoke courtyard and firewall mansard | 17k |

