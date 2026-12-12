# tb.api - primitives for per-building generators

`from tb.api import *` (run the generator with `run_generator.py`, which puts the library on the path).
Also exported: `math`, `np`, `Polygon`, `Point`.

## Contents
- Conventions
- Model: setup, footprints, walls, solids, roofs, preset parts, output
- Footprint helpers
- Wall-plane (Face) primitives: openings, facade pieces, mouldings, columns
- Roles (materials)
- Recipes

## Conventions

- Local metres: x east, y north, z up; origin = the OSM footprint centroid (osm.json `origin`). The GLB is written
  Y-up automatically.
- Polygons are shapely Polygons, counter-clockwise; holes are courtyards.
- A **Face** `F` is a wall plane from point a to point b with outward normal n. On it, `s` runs along the wall
  (0..F.L), `h` is height above `F.z0`, `d` is depth: **positive d goes into the wall**, negative d stands out.
- An opening ("hole") is a tuple `(s0, s1, z_bottom, z_spring, arched)`: z_spring is the top of the straight part;
  an arched hole rises a further (s1 - s0) / 2. Primitives that make openings return their hole; cut the wall
  around holes with `wall_with_holes` (or `window_grid`, which does it).
- `role` / `m` arguments are material names = colour roles (see Roles).
- `lod` (2 high, 1 medium, 0 low): pass `m.lod` so the runner can lower detail over budget.

## Model

| call | what it does | example |
|---|---|---|
| `Model(here, name, osm='osm.json', colors=None, grammar='classic', city=None, evidence=None, limits=None, camera=None, max_triangles=25000, detail='high')` | one building; `here` = `__file__` (outputs go next to it); `osm=None` for no OSM | `m = Model(__file__, 'Opera', city='Yerevan', colors={'wall': '#a4a39b'})` |
| `m.lod` | current detail level 2 / 1 / 0 | `sides = 10 if m.lod >= 2 else 6` |
| `m.color(role, hex)` | add / change a colour role, returns the role | `gold = m.color('gold', '#c9a64a')` |
| `m.footprint(ref='osm', simplify=0.0)` | OSM outline: `'osm'` (target) or `'osm:way/ID'` (a building:part or neighbour in osm.json) | `core = m.footprint('osm:way/412870637')` |
| `m.edges(poly)` | walls of a polygon: dicts `i, a, b, n, len, faces` (compass), `street` (road name / True / None); outer ring first, then courtyards | `south = [e for e in m.edges(fp) if e['faces'] == 'S']` |
| `m.corners(poly)` | per edge `(start, end)` corner signs (+1 convex, -1 reflex) for `ends=` of cornices/bands | `cornice(F, 0, L, 15, ends=m.corners(fp)[e['i']])` |
| `m.wall(a, b, n, z0=0.0)` | a Face on any line | `F = m.wall(e['a'], e['b'], e['n'], z0=13)` |
| `m.wall_of(part_id, i)` | the Face of edge i of a built preset part | `F = m.wall_of('main', 0)` |
| `m.at_frac(part_or_poly, u, v)` | point at fractions of the minimum rectangle (u along the long side, v across, -0.5..0.5) | `x, y = m.at_frac(fp, 0.3, 0)` |
| `m.prism(role, poly, z0, z1, top=None)` | vertical extrusion (walls + top in `top` role, default same) | `m.prism('wall', rect(0, 0, 8, 6), 0, 4, top='roof_flat')` |
| `m.box(role, cx, cy, w, d, z0, z1, angle=0, top=None)` | box | `m.box('chimney', x, y, 0.9, 0.6, z - 0.3, z + 1.2)` |
| `m.cylinder(role, cx, cy, r, z0, z1, sides=12)` | polygonal cylinder | `m.cylinder('wall', 0, 0, 3, 20, 24, sides=16)` |
| `m.lathe(role, cx, cy, z0, z1, r, profile, sides=12)` | solid of revolution; profile `[(f 0..1 up, radius factor)]` | `m.lathe('roof', 0, 0, 30, 36, 4, [(0, 1), (0.5, 0.8), (1, 0)])` |
| `m.fill(role, poly, z)` | flat polygon (with holes) | `m.fill('roof_flat', fp, 13)` |
| `m.quad(role, a, b, c, d)`, `m.tri(role, a, b, c)` | raw 3D faces (x, y, z); counter-clockwise seen from outside | `m.tri('roof', p0, p1, apex)` |
| `m.terraces(poly, z0, steps, role='wall', top='roof_flat', parapet=0.0)` | stepped set-back volumes `[(inset, height), ...]`; returns top z | `top = m.terraces(fp, 30, [(3, 4), (6, 4)])` |

### Roofs (all return the roof height function `zf(x, y)` unless noted)

| call | example |
|---|---|
| `m.roof_flat(poly, z, parapet=0.0, parapet_w=0.25)` (returns None) | `m.roof_flat(fp, 13, parapet=0.8)` |
| `m.roof_hipped(poly, z, pitch=22, overhang=0, ridge_height=None, kind='hipped', role='roof', fascia=True, firewalls=None)` - any footprint, straight-skeleton approximation; `kind='pyramid'`; `ridge_height` flattens the top; `firewalls=[edge indices]` = party walls the roof does not slope down to (the wall rises to the roof) | `zf = m.roof_hipped(fp, 14.3, pitch=18, overhang=0.35)` |
| `m.roof_mansard(poly, z, height=3.2, lower_pitch=65, upper_pitch=15, role='roof', firewalls=None)` | `zf = m.roof_mansard(fp, eave, 3.6, 62, 14, firewalls=party)` |
| `m.roof_gable(poly, z, pitch=35, ridge='long', role='roof', gable_role='wall')` - over the minimum rectangle, closes the gable ends | `m.roof_gable(rect(0, 0, 10, 8), 6, pitch=40)` |
| `m.dome(cx, cy, r, z, height=None, kind='dome', role='roof', sides=16)` - `'dome'`, `'onion'`, `'cone'`; returns top z | `m.dome(0, 0, 4, 22, kind='onion', role='gold')` |
| `m.drum(cx, cy, r, z, height, sides=12, windows=6, roof='cone', roof_height=None, role='wall', roof_role='roof')` - Armenian/Georgian church drum with slit windows; returns top z | `top = m.drum(x, y, 3.2, 12, 5, roof='cone')` |
| `m.dormer(a, b, n, s, z, roof_g, w=1.1, h=1.5, style='gable')` - on the slope above wall a-b at s; `roof_g` from `roof_profile`; style `gable`, `arch`, `flat` | `m.dormer(e['a'], e['b'], e['n'], 4.5, eave, g, style='arch')` |
| `m.roof_z(part_id, x, y)` - roof height of a built preset part | `z = m.roof_z('main', x, y)` |

### Preset parts (the spec.json engine)

| call | example |
|---|---|
| `m.part(footprint, id=None, **cfg)` - queue a volume dressed by presets; cfg = the spec.json part keys (`floors`, `ground_floor_height`, `floor_height`, `floor_heights`, `grammar`, `facade`, `street`, `other`, `edges`, `street_edges`, `party_walls`, `cornice`, `roof` incl. `{'type': 'custom'}` = no roof, `base_height`, `colors`); see spec-format.md | `main = m.part(fp, id='main', floors=6, roof={'type': 'custom'})` |
| `m.build_parts()` - build all queued parts (touching equal roofs are joined); returns `{id: {'eaves', 'top', 'base', 'levels', 'edges', 'bays'}}` (`edges` has `street`, `party`, `faces`, `len`; `bays` = window-axis centres per edge index) | `info = m.build_parts()['main']` |
| `m.extras(items)` - spec.json extras (drum, dome, spire, chimney, box, cross, prism) with `at`, `at_frac`, `z: 'roof:main-0.3'` | `m.extras([{'type': 'cross', 'at': [0, 0], 'z': top, 'size': 1.6}])` |

### Output

| call | what it does |
|---|---|
| `m.save(views=None, embed=None, render=None)` | model.glb + checks + previews + viewer.html + credits.json + build_report.json (the runner sets views/embed/render from its options). Exits with code 3 when over `max_triangles` and a lower `m.lod` is possible (the runner reruns). |
| `m.finish()` | `(mesh, colours, report, polys)` without writing files |

## Footprint helpers

| call | example |
|---|---|
| `rect(cx, cy, w, d, angle=0.0)` - angle in degrees ccw from east | `court = rect(6.5, 3, 15, 9, angle=-11.7)` |
| `ring(points)` | `wing = ring([(0, 0), (12, 0), (12, 8), (0, 8)])` |
| `circle(cx, cy, r, sides=24, rotate=0.0)` | `hall = circle(c[0], c[1], 29.5, 40)` |
| `fit_circle(points)` -> `((cx, cy), r)` - least squares, e.g. on curved OSM vertices | `c, R = fit_circle([p for p in outer if p[1] < -29])` |
| `halfplane(a, b, size=500)` - the half-plane left of the line a -> b (for cutting) | `south_half = clip(hall, halfplane((1, -15), (0, -15)))` |
| `inset(poly, d)` - shrink (d > 0) / grow (d < 0), mitred | `tower = inset(fp, 4)` |
| `clip(poly, other)` - intersection, keeps edge numbers | `west = clip(fp, halfplane((0, 1), (0, 0)))` |
| `subtract(poly, *others)` - difference; a shape fully inside becomes a courtyard (hole) | `fp = subtract(m.footprint('osm'), court)` |
| `palette(name)` - starting colour from assets/palette.json | `palette('paris limestone')` |
| `roof_profile(kind='hipped', pitch=22, height=3.2, lower_pitch=65, upper_pitch=15, cap=None)` - g(d) rise at distance d from the eave | `g = roof_profile('mansard', height=3.6, lower_pitch=62, upper_pitch=14)` |

## Wall-plane primitives (F = a Face)

Face methods: `F.L` (length), `F.rect(m, s0, s1, h0, h1, d=0)` (flat rectangle at depth d),
`F.slab(m, s0, s1, h0, h1, proj, sides=(True, True), top=False, bottom=False, d0=0)` (a box standing proud by
`proj`), `F.q(m, (s, h, d) x4)`, `F.t3(m, (s, h, d) x3)`, `F.at(s, d)` -> (x, y), `F.P(s, h, d)` -> 3D point.

| call | example |
|---|---|
| `bays(s0, s1, pitch, count=None)` - centres of window axes | `cs = bays(0.5, F.L - 0.5, 3.2)` |
| `pick(selector, k, n)` - spec selectors: `'all'`, `'every 3 from 1'`, `[0, -1]`, `'2-5'`... | `if pick('every 4 from 2', k, len(cs)): ...` |
| `window(F, s, z_sill, w=1.3, h=1.9, arched=False, surrounds=False, hoods=False, sill=True, depth=0.22, mullion=True, transom=True, lod=2)` -> hole | `holes.append(window(F, c, 7.6, w=1.8, h=2.6, surrounds=True))` |
| `window_grid(F, s0, s1, levels, w=1.3, h=1.9, sill=0.9, pitch=3.3, count=None, floors=None, arched=False, surrounds=False, hoods=False, role='wall', skip=None, holes=(), lod=2)` - windows on every floor (`levels` = floor bottoms + wall top) and the wall around them; `skip(j, k)` leaves cells solid; extra `holes` are cut too; returns bay centres | `window_grid(F, 0, L, [0, 3.1, 5.9, 8.7], w=1.4, h=1.45, pitch=3.2)` |
| `wall_with_holes(F, s0, s1, z0, z1, holes, role='wall')` | `wall_with_holes(F, 0, L, 0, 13, holes)` |
| `arch_row(F, s0, s1, z0, height, count=None, pitch=3.5, pier=0.8, depth=1.6, back='shop_glass', role='wall', archivolt=True, lod=2)` - arcade with its wall; `back=None` leaves it open, `'reveal_dark'` = dark passage | `arch_row(F, 0, L, 0, 6, count=5)` |
| `portal(F, s, w=1.6, h=2.8, z=0.15, lod=2)` -> hole: door with stone architrave and hood | `holes.append(portal(F, L / 2))` |
| `door(F, s, w=1.3, h=2.4, z=0.15, canopy=False, arched=False, lod=2)` -> hole | `holes.append(door(F, c, z=0.45, canopy=True))` |
| `shop(F, s, w=2.6, z=0.45, h=3.2, arched=False, awning=False, lod=2)` -> hole: shop window with frame | `holes.append(shop(F, c, awning=True))` |
| `balcony(F, style, s0, s1, z, depth=None, lod=2)` - `iron`, `stone`, `soviet`, `soviet_glazed`, `glass`, `juliet` | `balcony(F, 'iron', 0.5, L - 0.5, 7.3)` |
| `cornice(F, s0, s1, z_top, depth=1.0, kind='classic', ends=(0, 0), lod=2, modillion_pitch=None)` | `cornice(F, 0, L, 13, 1.1, ends=corners[i], modillion_pitch=1.0)` |
| `band(F, s0, s1, z, height=0.2, proj=0.12, ends=(0, 0), role='trim')` - string course with its top at z | `band(F, 0, L, 4.3, ends=corners[i])` |
| `rustication(F, s0, s1, z0, z1, m='wall_ground', step=0.5)` - horizontal grooves | `rustication(F, 0, L, 0.3, 4.3)` |
| `curtain_wall(F, s0, s1, levels, spandrel=0.9, mullion_pitch=1.5, fin=0.12, role='spandrel')` | `curtain_wall(F, 0, L, [5 + 3.8 * j for j in range(12)])` |
| `column(F, s, z0, z1, d=-0.6, r=0.25, role='trim', sides=10)` - round column with base and capital, standing at depth d | `column(F, 0, 0, 6.6, d=-1.2, r=0.38)` |
| `colonnade(F, s0, s1, z0, z1, count, d=-1.5, r=0.3, entablature=0.9, role='trim')` - portico: columns + entablature slab back to the wall | `colonnade(F, 4, L - 4, 0, 9, 6, d=-3)` |
| `reveal(F, hole, depth)`, `glazing(F, hole, depth)`, `surround(F, hole, hood=False)` - the parts `window()` is made of, for custom openings | `reveal(F, h, 0.5); glazing(F, h, 0.5, mull=False)` |

## Roles (materials)

Main: `wall`, `wall_ground`, `trim`, `roof`, `roof_flat`, `frame`, `glass`, `plinth`, `door`, `balcony`,
`balcony_panel`, `railing`. Secondary (derived when not set): `sill`, `reveal`, `reveal_dark`, `shop_glass`,
`shop_frame`, `awning`, `canopy`, `step`, `mullion`, `spandrel`, `glass_rail`, `panel_joint`, `parapet`, `dormer`,
`chimney`, `fascia`, `roof_trim`. Any new role needs a colour: `m.color('gold', '#c9a64a')`. Material names in the
GLB are the role names.

## Recipes

- **Courtyard from the satellite**: read its corners off `satellite_grid.jpg`, `fp = subtract(fp, rect(...))`;
  preset parts and `m.edges` dress courtyard walls automatically.
- **Terraced row with firewalls**: `info = m.build_parts()[...]`, `party = [e['i'] for e in info['edges'] if
  e['party'] > 0.5]`, then `m.roof_mansard(fp, eave, ..., firewalls=party)` with the part's `roof={'type': 'custom'}`.
- **Round hall / apse**: `c, R = fit_circle(curved OSM vertices)`; upper storey `clip(circle(c, R - 2.6, 40),
  halfplane(...))`; for each edge on the arc: one window axis + a `column` at the joint; entablature as a `prism` of
  `subtract(circle(R_out), circle(R_in))`.
- **Tower on a podium**: `m.part(fp, floors=3, ...)`, then `m.part(inset(fp, 4), base_height=podium_top, floors=20,
  grammar='modern_glass')`.
- **Church**: two crossing `rect` parts with gable roofs (`ridge='long'` / `'short'`), `m.drum(...)` at the
  crossing on `z = eave + gable rise`, a `cross` extra on top.
