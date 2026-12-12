# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1", "numpy", "pillow", "certifi"]
# ///
"""Satellite reference for the agent's eyes only: Esri World Imagery around the building, with the OSM outline and
edge numbers drawn on top, a copy with a 5 m grid in the model's local metres (read positions of courtyards,
wings, domes for your generator), plus the measured roof colours.

  uv run fetch_imagery.py --dir charents-st-4 [--zoom 19] [--shift 1.5,-2]

The images go to a temporary folder (printed), NOT into the model folder, the repo or the model: Esri imagery is only
a visual reference here. Credit it as "Powered by Esri" when you describe how the model was made. --shift moves the
outline by dx,dy metres (east, north) when the photo is offset (tall buildings lean away from the image centre).
Never use Google or Yandex imagery.
"""
import argparse
import io
import json
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402

from tb import net  # noqa: E402
from tb.geo import ENU, edges  # noqa: E402

TILE = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
CREDIT = 'Powered by Esri | Esri, Maxar, Earthstar Geographics, and the GIS User Community'


def world_px(lon, lat, z):
    n = 256 * 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def roof_colours(img, mask, k=3):
    px = np.asarray(img, float)[mask]
    if len(px) < 20:
        return []
    lum = px.mean(1)
    g = px[:, 1] - (px[:, 0] + px[:, 2]) / 2
    keep = (lum > 45) & (g < 18)            # drop deep shadow and vegetation
    px = px[keep] if keep.sum() > 20 else px
    rng = np.random.default_rng(0)
    c = px[rng.choice(len(px), k, replace=False)]
    for _ in range(25):
        lab = np.argmin(((px[:, None] - c[None]) ** 2).sum(2), 1)
        c = np.array([px[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
    share = np.bincount(lab, minlength=k) / len(px)
    order = np.argsort(-share)
    return [('#%02x%02x%02x' % tuple(int(v) for v in c[i]), round(float(share[i]), 2)) for i in order]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dir', required=True, help='model folder with osm.json')
    ap.add_argument('--zoom', type=int, default=19)
    ap.add_argument('--margin', type=float, default=25)
    ap.add_argument('--shift', default='0,0')
    a = ap.parse_args()
    d = Path(a.dir)
    osm = json.loads((d / 'osm.json').read_text())
    enu = ENU(osm['origin']['lat'], osm['origin']['lon'])
    sx, sy = map(float, a.shift.split(','))
    ring = [(x + sx, y + sy) for x, y in osm['target']['rings'][0]]
    poly = Polygon(ring)
    x0, y0, x1, y1 = poly.bounds
    m = a.margin
    lo = enu.to_lonlat(x0 - m, y0 - m)
    hi = enu.to_lonlat(x1 + m, y1 + m)
    z = a.zoom
    px0, py0 = world_px(lo[0], hi[1], z)
    px1, py1 = world_px(hi[0], lo[1], z)
    tx0, ty0, tx1, ty1 = int(px0 // 256), int(py0 // 256), int(px1 // 256), int(py1 // 256)
    if (tx1 - tx0 + 1) * (ty1 - ty0 + 1) > 64:
        sys.exit('area too big for this zoom; use --zoom 18')
    mosaic = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            raw = net.get(TILE.format(z=z, x=tx, y=ty), gap=0.15)
            mosaic.paste(Image.open(io.BytesIO(raw)).convert('RGB'), ((tx - tx0) * 256, (ty - ty0) * 256))
    crop = mosaic.crop((int(px0 - tx0 * 256), int(py0 - ty0 * 256), int(px1 - tx0 * 256), int(py1 - ty0 * 256)))
    scale = 1
    if crop.width < 700:
        scale = 2
        crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)

    def to_img(x, y):
        lon, lat = enu.to_lonlat(x, y)
        wx, wy = world_px(lon, lat, z)
        return ((wx - px0) * scale, (wy - py0) * scale)
    mask_img = Image.new('L', crop.size, 0)
    inner = poly.buffer(-1.2)
    if not inner.is_empty and inner.geom_type == 'Polygon':
        ImageDraw.Draw(mask_img).polygon([to_img(*p) for p in inner.exterior.coords], fill=255)
    cols = roof_colours(crop, np.asarray(mask_img) > 0)
    tmp = Path(tempfile.gettempdir()) / 'tiny-buildings' / d.resolve().name
    tmp.mkdir(parents=True, exist_ok=True)
    plain = crop.copy()
    ImageDraw.Draw(plain).text((6, plain.height - 16), CREDIT, fill=(255, 255, 255))
    plain.save(tmp / 'satellite.jpg', quality=90)
    over = crop.copy()
    dr = ImageDraw.Draw(over)
    dr.polygon([to_img(*p) for p in ring], outline=(255, 60, 40))
    for i, (p, q, n) in enumerate(edges(poly)):
        mx, my = (p[0] + q[0]) / 2 + n[0] * 2.5, (p[1] + q[1]) / 2 + n[1] * 2.5
        u, v = to_img(mx, my)
        dr.text((u - 4, v - 6), str(i), fill=(255, 235, 60))
    dr.text((6, over.height - 16), CREDIT, fill=(255, 255, 255))
    over.save(tmp / 'satellite_outline.jpg', quality=90)
    # a grid in the model's local metres (x east, y north) to read positions of courtyards, wings, domes...
    grid = crop.copy()
    dg = ImageDraw.Draw(grid)
    g0x, g1x = int((x0 - m) // 5 * 5), int((x1 + m) // 5 * 5 + 5)
    g0y, g1y = int((y0 - m) // 5 * 5), int((y1 + m) // 5 * 5 + 5)
    for gx in range(g0x, g1x + 1, 5):
        col = (255, 255, 255) if gx % 10 == 0 else (170, 170, 170)
        dg.line([to_img(gx + sx, g0y + sy), to_img(gx + sx, g1y + sy)], fill=col, width=1)
        if gx % 10 == 0:
            u, v = to_img(gx + sx, y1 + m - 3 + sy)
            dg.text((u + 2, v), f'x{gx}', fill=(255, 255, 0))
    for gy in range(g0y, g1y + 1, 5):
        col = (255, 255, 255) if gy % 10 == 0 else (170, 170, 170)
        dg.line([to_img(g0x + sx, gy + sy), to_img(g1x + sx, gy + sy)], fill=col, width=1)
        if gy % 10 == 0:
            u, v = to_img(x0 - m + 1 + sx, gy + sy)
            dg.text((u, v - 12), f'y{gy}', fill=(255, 255, 0))
    dg.polygon([to_img(*p) for p in ring], outline=(255, 60, 40))
    dg.text((6, grid.height - 16), CREDIT + ' | grid: local metres, 5 m', fill=(255, 255, 255))
    grid.save(tmp / 'satellite_grid.jpg', quality=90)
    print(json.dumps({'satellite': str(tmp / 'satellite.jpg'), 'with_outline': str(tmp / 'satellite_outline.jpg'),
                      'with_grid': str(tmp / 'satellite_grid.jpg'),
                      'roof_colours_measured': cols,
                      'note': 'Measured colours are raw pixels (satellite light, often warmer/yellower than the real roof). '
                              'Use the dominant one, nudged towards neutral if the roof looks grey in photos.',
                      'credit': CREDIT, 'zoom': z}, indent=1))


if __name__ == '__main__':
    main()
