# The Tiny Yerevan look

Tiny Yerevan (https://tiny-yerevan.sjapi.tech) is a hand-built tiny 3D map of Yerevan. Its models are crisp low-poly
buildings with flat colours, true depth in every opening and roofs that copy the real ones. tiny-buildings
reproduces that look for any building. Credit the style as "Tiny Yerevan look (https://tiny-yerevan.sjapi.tech)".

## Contents
- Principles
- Colours
- Proportions by grammar
- Detail and budget
- What not to do

## Principles

1. **Geometry first.** Footprint, height and roof shape must be right before any detail. A recognisable silhouette
   beats ornaments.
2. **Flat colours, no textures.** One colour per material; shading comes from geometry (reveals, cornices, balcony
   slabs cast shadows). Never bake photos onto the model.
3. **Real depth.** Windows are holes with reveals (0.2-0.3 m), frames, mullions and sills; balconies stand out
   0.7-1.3 m; cornices project 0.5-1.2 m. This depth is what makes the style read at small sizes.
4. **All four sides.** Every wall gets windows on the bay grid (party walls stay blank). The unseen sides are plain
   and consistent with the seen ones.
5. **Invent nothing.** No extra floors, arches, dormers, courtyards, balconies or domes without evidence. When unsure,
   leave it out and say so.

## Colours

- **Walls**: from photos, never from memory of the city. Sample the lit wall in a daylight photo, ignore shadow and
  wet patches, then pick a slightly cleaner version of that colour. Polychrome stone (Yerevan tuff) gets its average.
- **Roofs**: from the satellite (`fetch_imagery.py` prints measured colours). Satellite light is warm; nudge the
  dominant colour towards neutral when photos show grey sheet or zinc. Each roof copies its own colour - a Paris zinc
  roof is blue-grey, a Yerevan sheet roof light grey-green, Soviet slate grey-brown, tiles terracotta.
- **Trim** (cornices, bands, surrounds): usually a lighter or stone-coloured version of the wall; stucco trim is
  often white or cream.
- **Frames**: white, brown or dark grey as photographed; Soviet blocks mostly white or brown.
- **Glass**: dark blue-grey (#33414b) for normal windows; lighter blue for curtain walls.
- `assets/palette.json` lists named starting colours (Yerevan tuffs, Paris limestone, brick variants, Soviet panel
  greys, zinc, slate, tiles). They are starting points; the photo wins.
- When there is no colour evidence at all, use a plausible neutral of the street (beige plaster, grey concrete) and
  write it in `limits`.

## Proportions by grammar

| grammar | ground floor | upper floors | window w x h, sill | bay |
|---|---|---|---|---|
| classic (Yerevan, Altbau) | 4.0-4.6 m, shops | 3.2-3.6 m | 1.3 x 1.9-2.1, 0.85-0.9 | 3.2-3.6 |
| Haussmann | 4.0-4.5 (+ entresol 2.8-3.0) | 3.0-3.5 | 1.2-1.3 x 2.3-2.5, 0.3-0.4 (French windows) | 2.9-3.2 |
| stalinist | 4.4-5.0, rusticated | 3.3-3.6 | 1.4 x 1.9-2.0, 0.9 | 3.2-3.5 |
| khrushchyovka | 2.9-3.1 | 2.7-2.8 | 1.4 x 1.45, 0.85 | 3.0-3.2 |
| brezhnevka / panel 9-16 | 2.8-3.0 | 2.8 | 1.5 x 1.5, 0.85 | 3.0-3.6 |
| office / glass | 4.5-6 lobby | 3.6-4.0 | curtain wall, spandrel 0.8-1.0 | 1.2-1.8 mullions |
| house | 2.9-3.0 | 2.8 | 1.1 x 1.4, 0.9 | 2.8-3.2 |

Count the window axes on the main front in a photo and set `bay_count` on that edge - it matters more than any
other facade number.

## Detail and budget

- Budget: 3k-25k triangles (`max_triangles`, default 25000). Small houses land at 1-3k, city blocks at 10-25k.
- Over budget the build drops to `medium` (no transoms, sparser modillions, square balusters) and then `low`. For
  very long blocks prefer a larger `bay_width` on side walls or `detail: medium` over losing the roof shape.
- Iron railings and balusters are the most expensive details; use them where the photos show them.

## What not to do

- No textures, no photo projection, no gradients.
- No logos or readable shop signs (they date fast and may be trademarks).
- No made-up colours "because the city is pink"; sample the evidence.
- No Google or Yandex imagery, not even as a reference.
