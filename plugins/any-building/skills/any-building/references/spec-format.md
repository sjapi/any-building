# spec.json reference (quick path and preset parts)

A spec.json describes a plain building with presets only (`build.py`). The same part keys are the `**cfg` of
`Model.part()` in a generator, so this page is also the reference for preset parts inside `build_<slug>.py`.
The schema is `assets/spec.schema.json`; `validate_spec.py` checks it and names the JSON path of every error.
Units are metres and degrees. The local frame: x east, y north, origin at the OSM footprint centroid (the `origin` in
osm.json). All keys are optional unless marked **required**.

## Contents
- Top level
- Parts and footprints
- Heights
- Facades (street / other / edges), selectors, ground floor, balconies, floor overrides
- Cornice
- Roof (and dormers)
- Colours
- Extras
- Camera, evidence
- Recipes

## Top level

| key | meaning |
|---|---|
| `name` **required** | display name ("Charents St 4") |
| `slug` | folder-safe id, lowercase-hyphen |
| `city` | city name (used in the Sketchfab description and tags) |
| `osm` | path to the osm.json written by fetch_osm.py, relative to the spec (normally `"osm.json"`) |
| `grammar` | `classic` (default), `stalinist`, `soviet_panel`, `modern_glass`, `house`, `tower`, `church` |
| `detail` | `high` (default), `medium`, `low` - lower detail drops transoms, modillions, turned balusters |
| `max_triangles` | budget, default 25000; over it the build retries at lower detail automatically |
| `colors` | colour roles, see Colours |
| `parts` **required** | list of volumes, see Parts |
| `extras` | domes, drums, spires, chimneys, boxes, crosses |
| `camera` | `{"hero_azimuth": 200, "hero_elevation": 35}`: the hero render's camera direction (compass degrees from the building to the camera). Default: the main street corner |
| `evidence` | what you used (see Evidence) |
| `notes`, `limits` | free text; `limits` goes into the Sketchfab description - state guesses here |

## Parts and footprints

Each part is one volume with its own floors, facades and roof.

```json
{"id": "main", "footprint": "osm", "floors": 6, ...}
```

`footprint` forms:

| form | meaning |
|---|---|
| `"osm"` | the fetched target building |
| `"osm:way/123"` | a `building:part` (listed in osm.json `parts`) or a neighbour from osm.json |
| `"part:main"` | the footprint of an earlier part (e.g. a tower on a podium with `inset`) |
| `{"rect": {"center": [x, y], "size": [w, d], "angle": 30}}` | rectangle; angle counter-clockwise from east |
| `{"circle": {"center": [x, y], "radius": 6, "sides": 16}}` | regular polygon |
| `{"ring": [[x, y], ...]}` | any outline in local metres (counter-clockwise or not, fixed automatically) |
| `{"ref": "osm", "subtract": [{...}], "clip": {...}}` | cut an outline: `subtract` removes shapes, `clip` keeps the overlap |

Party walls are closed and blank down to the ground (the model stands alone). Courtyards (holes in the footprint)
get walls too; their edge numbers come after the outer ring.

Other part keys: `inset` (shrink the footprint by metres - setbacks), `simplify` (metres, default 0: the OSM ring is
already simplified at 0.25 m), `base_height` (the part starts this high: upper volumes, bridges), `party_walls`
(`"blank"` default, or `"windows"` to put windows above lower neighbours), `street_edges` (list of edge indices that
are street walls - overrides road detection), `colors` (roles that differ on this part), `note`.

A footprint that a cut splits in two becomes two parts with the same settings (`main`, `main_2`).

Edge indices: `build.py` prints a table and draws `previews/plan.jpg` (red = street, grey = other, blue = party wall).
fetch_osm.py prints the same table for the OSM target. Indices follow the footprint ring counter-clockwise.

## Heights

`floors` **required** (all storeys above ground incl. the ground floor; attic storeys inside a mansard are NOT
floors), `ground_floor_height`, `floor_height`, or `floor_heights: [4.3, 3.0, 3.5, ...]` (one per floor, overrides
both). Eave height = their sum. Typical: classic 4.0-4.6 + 3.2-3.6; Soviet 2.8-3.1 + 2.7-2.8; offices 4.5-5 + 3.6-4.0;
houses 2.9 + 2.8. Check against OSM `height` / `building:levels` (osm.json `height`) and photos.

## Facades

Configs merge in this order: grammar default -> (other-side default for non-street walls) -> `facade` (all walls) ->
`street` or `other` -> `edges["<i>"]`. Dicts merge key by key; lists replace.

| key | meaning |
|---|---|
| `kind` | `classic`, `plain` (punched windows), `panel` (with `panel_joints`), `curtain` (glass with spandrels and mullions), `ribbon` (strip windows), `blank` |
| `bay_width` | window axis spacing (classic 3.0-3.6, Soviet 3.0-3.2, curtain mullion spacing 1.2-1.8) |
| `bay_count` | exact number of axes on this wall (overrides `bay_width`; best for the main front - count them in a photo) |
| `margin` | wall left blank at each end |
| `window` | `{"w": 1.3, "h": 1.9, "sill": 0.9, "shape": "rect"/"arch", "mullion": true, "transom": true, "reveal_depth": 0.22}` |
| `surrounds`, `hoods`, `sills` | architraves around windows (street walls only unless `surrounds_all`), cornice hoods over them, sills |
| `bands` | string courses at the floor line of these floors: `[1]` = over the ground floor; a negative index counts from the top and puts the band just under that floor's window sills |
| `panel_joints` | dark panel seams on each floor line and bay line |
| `balconies` | list of balcony rules (below) |
| `ground` | ground floor (below) |
| `floor_overrides` | per-floor changes (below) |
| `blank_bays`, `blank_floors` | selectors for axes / floors without openings |
| `spandrel_h`, `mullion_pitch` | curtain / ribbon proportions |

### Selectors

Used for bays (window axes, 0 = the first along the wall, counter-clockwise) and floors (0 = ground floor):
`"all"`, `"none"`, `"center"`, `"ends"`, `"inner"`, `"odd"`, `"even"`, `"every 3"`, `"every 3 from 1"`, `"2-5"`,
`[0, 4, -1]` (negative counts from the end). Floors also: `"upper"` (1..top), `"top"`.

### Ground floor (`ground`)

`style`: `shops` (shop windows with frames and transom), `windows` (raised windows), `glass` (lobby glazing),
`arcade` (deep arches), `blank`. `doors`: bay selector for entrances; `door_style`: `door`, `portal` (stone
architrave + hood), `canopy` (Soviet entrance with a canopy slab). Also `door_w`, `door_h`, `arched_doors`,
`arched_shops`, `shop_w`, `awnings` (true), `rusticated` (grooves on the ground floor), `plinth` (height of the base
course), `pier` (arcade pier width), `window` (ground-floor window override).

### Balconies (`balconies: [rule, ...]`)

`{"style": "iron", "floors": [2, 5], "bays": "all", "width": 1, "depth": 0.9, "street_only": true}`

styles: `iron` (slab + railing), `stone` (slab on corbels + balusters), `soviet` (slab + solid parapet panel),
`soviet_glazed` (glazed-in loggia box), `loggia` (recessed), `glass` (glass railing), `juliet` (French window with a
rail, no slab). `width`: bays covered (1 = one axis) or `"span"` = continuous along the whole wall (Haussmann
balcons filants). A later rule wins when two match.

### Floor overrides (`floor_overrides: [...]`)

`{"floors": [1], "bays": "all", "window": {"h": 1.6}, "hoods": false, "surrounds": true, "sills": true, "blank": false}`
- e.g. a lower entresol, an arched top floor (`"window": {"shape": "arch"}`), blank attic axes.

## Cornice

`"cornice": {"type": "classic", "depth": 1.0}` - `classic` (frieze, bed moulding, modillions, corona), `simple`
(two-step slab), `none`. Depth 0.3-0.6 for plain buildings, 0.8-1.4 for grand ones.

## Roof

| type | keys |
|---|---|
| `flat` | `parapet` (height), `parapet_w` |
| `hipped` | `pitch` (deg, 15-30 typical), `overhang`, `ridge_height` (caps the roof: a flat top above it), `dormers`, `join` (false = do not share the surface with touching parts) |
| `pyramid` | as hipped (steeper pitch, 35-50) |
| `mansard` | `height` (of the steep part, 2.5-4), `lower_pitch` (55-75), `upper_pitch` (10-20), `dormers` |
| `gable` / `shed` | `pitch`, `ridge` (`long` default / `short`: ridge along the long or short side), `overhang`, `dormers` |
| `dome` / `onion` / `cone` | `radius` (default: inscribed), `height`, `sides` |
| `none` | a flat lid |
| `custom` | nothing: a generator adds its own roof (`m.roof_mansard(..., firewalls=...)`, domes...) |

`dormers`: `{}` or `{"edges": "street" | "all" | [0, 3], "w": 1.1, "h": 1.5, "every": 1, "style": "gable" | "flat" | "arch"}`
- one dormer on each window axis (`every` 2 = every other axis) of the chosen walls.

Hipped, pyramid and mansard roofs follow any footprint (L, U, courtyards) with a straight-skeleton approximation.

## Colours

`colors` maps roles to `#rrggbb`. Main roles - set these from evidence:

`wall`, `roof`, `trim` (cornices, bands, surrounds; default lighter wall), `wall_ground` (ground floor; default wall),
`frame` (window frames), `glass`, `plinth`, `door`, `balcony` (slabs, balusters), `balcony_panel`, `railing`.

Secondary roles (sensible defaults): `sill`, `reveal`, `reveal_dark`, `shop_glass`, `shop_frame`, `awning`, `canopy`,
`step`, `mullion`, `spandrel`, `glass_rail`, `panel_joint`, `parapet`, `dormer`, `chimney`, `fascia`, `roof_flat`
(flat roof parts and mansard tops), `roof_trim`. Any other lowercase key is allowed and can be used by extras
(`"color": "dome_gold"`). Material names in the GLB are the role names (per-part overrides get `_<part id>`).

## Extras

```json
{"type": "drum", "part": "nave", "at_frac": [0, 0], "z": "nave+1.5", "radius": 3, "height": 5, "sides": 12,
 "windows": 6, "roof": "cone", "roof_height": 4, "roof_color": "#6d7378"}
```

| type | keys |
|---|---|
| `box`, `chimney` | `size: [w, d, h]`, `angle` |
| `cylinder` | `radius`, `height`, `sides` |
| `drum` | `radius`, `height`, `sides`, `windows` (arched slits), `roof` (cone/dome/onion), `roof_height`, `roof_color` |
| `dome`, `onion` | `radius`, `height`, `sides` |
| `spire`, `cone` | `radius`, `height`, `sides` |
| `pyramid` | `size: [w, d, h]` |
| `cross` | `size` (height), `angle` |
| `prism` | `ring: [[x, y], ...]`, `height` |

Position: `at: [x, y]` (local metres), `at_frac: [u, v]` with `part` (u along the part's long side, v across, both
-0.5..0.5; [0, 0] = centre), or `at: "<part id>"` (its centroid). Height `z`: a number, `"<part id>"` (its eave
height), `"roof:<part id>"` (the roof surface at that point), each with an optional offset `"main+1.2"`,
`"roof:main-0.3"`. `color`: a role, a key of `colors`, or `#rrggbb`. `id` lets later extras stack on top (`z: "<id>"`).

## Evidence

```json
"evidence": [
  {"type": "photo", "source": "Wikimedia Commons", "url": "https://commons.wikimedia.org/wiki/File:...", "used_for": "wall colour, 7 axes"},
  {"type": "photo", "source": "user", "file": "my-building/evidence/photos/user_IMG_1.jpg", "used_for": "courtyard side"},
  {"type": "imagery", "source": "Esri World Imagery", "used_for": "roof colour and shape"},
  {"type": "web", "source": "Wikipedia", "url": "https://...", "used_for": "built 1954, architect"}
]
```

`type`: photo, imagery, web, user, osm, other. Author, licence and date are copied from evidence/photos.json when the
url, title or file matches a fetched photo.

## Recipes

The specs in `assets/examples/` are for reading. To build one, fetch its OSM id (in its `evidence`) with
`fetch_osm.py --dir <slug>` and copy the spec into that folder as `spec.json`.

- **Yerevan / Tbilisi tuff block**: `classic`, wall from photo (pink #c99a86, orange #c4805c, mauve #8f6c63...),
  shops on streets, iron balconies on some axes, hipped sheet roof from satellite. See `assets/examples/charents-st-4.spec.json`.
- **Khrushchyovka**: `soviet_panel` + `"facade": {"kind": "plain", "panel_joints": false}` for brick ones; entrances
  as `ground.doors` with `door_style: canopy` on the entrance side; `soviet` / `soviet_glazed` balconies in columns;
  low hipped roof (16-20 deg, `overhang` 0.3) or flat with parapet. See `assets/examples/kyiv-khrushchyovka.spec.json`.
- **Haussmann**: `classic`, `floor_heights` with a low entresol, iron `span` balconies on floors 2 and 5, `juliet`
  rails between, rusticated shop floor, `mansard` with `dormers`. See `assets/examples/paris-haussmann.spec.json`.
- **Glass office tower on a podium**: part `podium` (`modern_glass`, 2 floors, footprint osm), part `tower`
  (`"footprint": "part:podium", "inset": 4, "base_height"`: podium height, 20 floors).
- **Armenian church**: part `nave` (`church`, cross-shaped `ring` or two `rect` parts with perpendicular gable
  ridges via `"ridge": "short"`), extra `drum` with `roof: cone`, `sides: 12` at the crossing.
- **Small house**: `house`, gable or hipped with `overhang`, a `chimney` extra at `z: "roof:main-0.3"`.
