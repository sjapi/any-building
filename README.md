# any-building

Turn any real building into a 3D model, just by asking.

> *"Make a 3D model of the Empire State Building"*

Your AI assistant finds the building on the map, looks at photos and satellite images, builds a 3D model, and checks it against the photos until it looks right.

## Examples

Each of the first three was made from that one sentence, nothing else, in about 6–7 minutes.

**Empire State Building, New York**

![Empire State Building, made by any-building](examples/empire-state-building/previews/hero.jpg)

**Sydney Opera House**

![Sydney Opera House, made by any-building](examples/sydney-opera-house/previews/west.jpg)

**Taj Mahal, Agra**

![Taj Mahal, made by any-building](examples/taj-mahal/previews/hero.jpg)

**Opera and Ballet Theatre, Yerevan**

![Yerevan Opera, made by any-building](examples/yerevan-opera/previews/hero.jpg)

To spin a model around, open its `viewer.html` in the [examples](examples) folder.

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
