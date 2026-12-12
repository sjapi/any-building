# Evidence and licensing

## Contents
- Order of trust
- Sources and their licences
- What goes into the outputs
- credits.json
- Sharing the model

## Order of trust

1. What the user says and sends (their photos, links, hints like "9 floors, green roof").
2. Recent street-level photos (Wikimedia Commons, Mapillary, photos found by web search). Prefer photos from the last
   few years: murals, new cladding and rebuilt roofs change buildings.
3. OpenStreetMap tags (height, building:levels, roof:shape, roof:colour, building:colour, building:material).
4. Satellite imagery for roof shape and colour.
5. Typical values for the building type (last resort; say so in `limits`).

## Sources and their licences

| source | how | licence / terms | how to credit |
|---|---|---|---|
| OpenStreetMap | resolve.py (Nominatim), fetch_osm.py (Overpass), honest User-Agent, 1 req/s, back-off on 429/5xx | ODbL 1.0 - the model is a Produced Work | "(c) OpenStreetMap contributors" (automatic) |
| Wikimedia Commons | fetch_photos.py (no key) | per file: CC BY, CC BY-SA, CC0, PD... (recorded) | author + licence + file page (automatic from photos.json) |
| Mapillary | fetch_photos.py when `MAPILLARY_TOKEN` is set | CC BY-SA 4.0 | "Mapillary contributors" + link (automatic) |
| user photos and links | fetch_photos.py --file / --url | the user's; unknown for links | "provided by the user"; ask before crediting a stranger's photo publicly |
| web search results | your own search tool | the page's terms - look, do not copy | add a `web` evidence entry with the URL |
| Esri World Imagery | fetch_imagery.py, tiles fetched on the fly into a temp folder | Esri terms: visual reference with attribution | "Powered by Esri" + sources (automatic when an `imagery` evidence entry mentions Esri) |
| Google Maps / Earth / Street View / 3D tiles, Yandex | **never** | - | - |

Photos and imagery guide the eye only: colours are re-picked as flat values, geometry is written as numbers in the
spec. Nothing from a photo or satellite image is embedded in the GLB.

## What goes into the outputs

- `model.glb`, `previews/`, `viewer.html`: geometry and flat colours only; asset.copyright in the GLB carries the
  credit line.
- `evidence/photos/`: thumbnails you fetched, for your own comparison. Do not publish this folder with the model
  unless every photo's licence allows it (CC BY / BY-SA / CC0 with credit).
- Satellite images stay in the system temp folder (`fetch_imagery.py` prints the path). Never copy them into the model
  folder or a repository.

## credits.json

Written by build.py from osm.json and `spec.evidence`:

```json
{"model": "...", "style": "Tiny Yerevan look (https://tiny-yerevan.sjapi.tech)",
 "data": [{"source": "OpenStreetMap", "license": "ODbL 1.0", "attribution": "(c) OpenStreetMap contributors", "url": "..."}],
 "photos": [{"source": "Wikimedia Commons", "title": "...", "author": "...", "license": "CC BY-SA 4.0", "url": "..."}],
 "imagery": [{"source": "Esri World Imagery", "attribution": "Powered by Esri ..."}]}
```

## Sharing the model

- Suggested model licence: CC BY 4.0, with the OSM attribution kept (ODbL Produced Work). The code of this skill is MIT.
- If the user shares the model, the credit line from credits.json (also shown in viewer.html) must go with it.
- A building's architecture can be protected in a few countries (e.g. no freedom of panorama for some recent
  buildings in France); a stylized model for personal use is fine, commercial use of famous recent buildings may need
  permission - mention it if the user plans to sell the model.
