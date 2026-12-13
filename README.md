# any-building

Turn any real building into a 3D model, just by asking.

> *"Make a 3D model of the Empire State Building"*

Your AI assistant finds the building on the map, looks at photos and satellite images, builds a 3D model, and checks it against the photos until it looks right.

![Six buildings made by any-building, shown at the same scale](docs/images/same-scale.jpg)

⭐ **If it saves you a weekend, a star helps other people find it.**

## Examples

Each was made from one sentence, nothing else, in about 6–7 minutes.

| | |
|:---:|:---:|
| <img src="examples/empire-state-building/previews/hero.jpg" width="380" alt="Empire State Building, made by any-building"><br>**Empire State Building**, New York · [3D](https://sketchfab.com/3d-models/empire-state-building-new-york-8321ad440dba4b48b7eaa94e035563f5) | <img src="examples/petronas-towers/previews/hero.jpg" width="380" alt="Petronas Towers, made by any-building"><br>**Petronas Towers**, Kuala Lumpur · [3D](https://sketchfab.com/3d-models/petronas-twin-towers-kuala-lumpur-683bbedb6c3144388cb2254a06121277) |
| <img src="examples/big-ben/previews/hero.jpg" width="380" alt="Big Ben, made by any-building"><br>**Big Ben**, London · [3D](https://sketchfab.com/3d-models/big-ben-elizabeth-tower-london-544a7ebf6ac74de9903833fc74811803) | <img src="examples/sydney-opera-house/previews/west.jpg" width="380" alt="Sydney Opera House, made by any-building"><br>**Sydney Opera House** · [3D](https://sketchfab.com/3d-models/sydney-opera-house-dab525324bb447e5ac9ee2c34259f425) |
| <img src="examples/taj-mahal/previews/hero.jpg" width="380" alt="Taj Mahal, made by any-building"><br>**Taj Mahal**, Agra · [3D](https://sketchfab.com/3d-models/taj-mahal-agra-ce3d1b0f7f184a3b9b64f908a2715e82) | <img src="examples/brno-cathedral/previews/hero.jpg" width="380" alt="Cathedral of St. Peter and Paul, made by any-building"><br>**Cathedral of St. Peter and Paul**, Brno · [3D](https://sketchfab.com/3d-models/cathedral-of-st-peter-and-paul-brno-59209e672c3e4ebe85a6783fada2e9f2) |

Click **3D** to spin a model on Sketchfab, or open its `viewer.html` in the [examples](examples) folder.

## What you get

- **A 3D model** (`model.glb`) you can open in Blender, games, AR apps, or upload to Sketchfab
- **Pictures** of the building from every side
- **A web page** where you can spin the model around (just double-click `viewer.html`)
- **Credits** for the map data and photos used

The style is clean and low-poly, the same look as [Tiny Yerevan](https://tiny-yerevan.sjapi.tech), a hand-built 3D map of Yerevan.

## Install (2 steps)

You need [Claude Code](https://claude.com/claude-code). Type these two lines into it:

```
/plugin marketplace add sjapi/any-building
/plugin install any-building@any-building
```

That's it.

**Codex or OpenCode?** One line in your terminal:

```
npx skills add sjapi/any-building -a codex -g      # Codex
npx skills add sjapi/any-building -a opencode -g   # OpenCode
```

Codex needs internet access switched on, and Cursor and claude.ai work too: see [docs/install.md](docs/install.md).

## How to use

Just ask in plain words:

- *"Make a 3D model of the Eiffel Tower"*
- *"3D model of my house: 12 Example St, Tbilisi"*
- *"Model this building: https://www.openstreetmap.org/way/32696030"*

**Want a better result? Tell it more.** Anything helps:

- the address or a map link
- your own photos (drag them in, or paste links)
- details like *"9 floors, green roof, arch to the courtyard"*

The files appear in a new folder named after the building.

## What works well, and what doesn't

**Works well:** apartment blocks, classic city buildings, offices, towers, houses, churches, theaters.

**Simplified:** very unusual shapes (curvy glass buildings, heavily carved domes). You'll get the overall shape, not every detail.

**Needs the map:** the building should be on [OpenStreetMap](https://www.openstreetmap.org). If it isn't, give it photos and the address. It will estimate, but less accurately.

## Credits

Map data © OpenStreetMap contributors. Keep this credit when you share a model. More in [docs/credits.md](docs/credits.md).

Curious how it works inside? See [docs/how-it-works.md](docs/how-it-works.md).

Made by [@032zolotarev](https://x.com/032zolotarev) · Code under the MIT license
