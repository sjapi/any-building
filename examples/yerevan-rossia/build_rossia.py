"""Rossia Cinema (now Rossia Mall), Yerevan - Tigran Mets Ave 16 (1975, A. Tarkhanyan, S. Khachikyan, G. Poghosyan).

Evidence: OSM way/31624086 (whole complex outline, building:levels=4, flat), Wikimedia Commons photos
'Cinema Rossia (Ayrarat) in Yerevan.jpg' (2025) and 'Ռոսիա կինոթատրոն.jpg' (2008), Esri World Imagery.

Massing notes
- The cinema is the central transverse band of the cross-shaped outline (x -48..46, y -4..40). Satellite: two
  roof shells side by side, west shell x -48..-12, east shell x -6..30, each sloping UP towards the gap at x ~ -9,
  with a ribbed metal strip along each high edge; a low flat terrace x 30..45 in front of the east shell.
- Photos (from the north): each shell is a huge concrete "wing": a vertical fascia whose top edge sweeps up in a
  concave curve to the peak, bottom lip nearly level; deep dark cantilevered soffits over a glazed set-back hall.
  Peak heights scaled off the 2008 photo (95 m width = 1120 px): east shell ~31 m, west shell ~26 m, outer ends
  ~18-21 m top, lip ~11-14 m (estimates, +-2 m).
- Podium: 1-2 storey shops ~6.5 m all round the cinema (photos).
- North arm (y 40..61) and south arm (y -68..-4): lower mall blocks, flat roofs; heights guessed 7.5 and 10 m.
- Colours: weathered warm-grey concrete from photos; shell top rust-brown and terrace light from the satellite.
"""
from tb.api import *

m = Model(__file__, 'Rossia Cinema', city='Yerevan', grammar='modern_glass',
          colors={'wall': '#a49886', 'wall_ground': '#8f877a', 'trim': '#b3a894', 'roof': '#7a5c44',
                  'roof_flat': '#a7a596', 'frame': '#4a4c4e', 'glass': '#2f3a42', 'shop_glass': '#3a4650',
                  'parapet': '#9d927f', 'reveal_dark': '#2e2d2b', 'spandrel': '#8a8172'},
          evidence=[
              {'type': 'osm', 'source': 'OpenStreetMap way/31624086', 'used_for': 'outline of the whole complex'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Cinema Rossia (Ayrarat) in Yerevan.jpg',
               'used_for': 'shell profiles, fascia colour, podium shops'},
              {'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Ռոսիա կինոթատրոն.jpg',
               'used_for': 'shell heights scaled from the frontal view, soffits, skylight strip'},
              {'type': 'imagery', 'source': 'Esri World Imagery',
               'used_for': 'position of the two shells and the gap, roof colours, terrace'}],
          limits='Shell heights are scaled from photos (about +-2 m); the shell curves are simplified to one '
                 'power curve. The north and south mall arms are plain boxes with guessed heights. The south, '
                 'east and west sides of the shells are inferred from the north view and the satellite. '
                 'Signs, billboards and kiosks are left out.',
          camera={'hero_azimuth': 20, 'hero_elevation': 22})
lod = m.lod
m.color('metal', '#5a6064')
m.color('soffit', '#3b3935')

fp = m.footprint('osm')
Y0, Y1 = -4.5, 40.6                     # cinema band from the OSM vertices (y -3..-4.7 and 39.1..40.6)
band = clip(fp, Polygon([(-60, Y0), (60, Y0), (60, Y1), (-60, Y1)]))
north_arm = clip(fp, Polygon([(-60, Y1), (60, Y1), (60, 80), (-60, 80)]))
south_arm = clip(fp, Polygon([(-60, -80), (60, -80), (60, Y0), (-60, Y0)]))

PODIUM = 6.5
shops = {'ground': {'style': 'shops', 'doors': 'every 4 from 1'}}
m.part(band, id='podium', floors=1, ground_floor_height=PODIUM, street=shops, other=shops,
       cornice={'type': 'simple', 'depth': 0.4}, roof={'type': 'flat', 'parapet': 0.6})
m.part(north_arm, id='north', floors=1, ground_floor_height=5.5, street=shops, other=shops,
       facade={'kind': 'ribbon'}, cornice={'type': 'simple', 'depth': 0.4}, roof={'type': 'flat', 'parapet': 0.5})
m.part(south_arm, id='south', floors=3, ground_floor_height=4.2, floor_height=3.0, street=shops, other=shops,
       facade={'kind': 'ribbon'}, cornice={'type': 'simple', 'depth': 0.4}, roof={'type': 'flat', 'parapet': 0.5})
m.build_parts()

# ---- the two shells ---------------------------------------------------------------------------------------------
SY0, SY1 = Y0 - 1.0, Y1 - 1.5           # shells overhang the south front a little (photo: lip over the shops)
GAP_W, GAP_E = -12.0, -6.0             # gap between the shells (satellite)
shells = [
    # x_out, x_peak, top_out, top_peak, lip_out, lip_peak, strip width
    dict(name='east', x_out=37.0, x_peak=GAP_E, top_out=21.0, top_peak=31.0, lip_out=14.0, lip_peak=10.5, strip=6.0),
    dict(name='west', x_out=-47.0, x_peak=GAP_W, top_out=17.0, top_peak=26.0, lip_out=13.5, lip_peak=10.0, strip=4.5),
]
N = 14 if lod >= 2 else (9 if lod == 1 else 6)


def prof(sh, t):
    """t = 0 outer eave .. 1 peak -> (top z, lip z); concave sweep upward (photos)."""
    top = sh['top_out'] + (sh['top_peak'] - sh['top_out']) * t ** 2.6
    lip = sh['lip_peak'] + (sh['lip_out'] - sh['lip_peak']) * (1 - t) ** 2   # tips lift (photos)
    return top, lip


for sh in shells:
    xo, xp = sh['x_out'], sh['x_peak']
    east = xp < xo                       # east shell: outer edge is east, x decreases towards the peak
    ts = [i / N for i in range(N + 1)]
    xs = [xo + (xp - xo) * t for t in ts]
    P = [prof(sh, t) for t in ts]
    for i in range(N):
        xa, xb = xs[i], xs[i + 1]
        (ta, la), (tb, lb) = P[i], P[i + 1]
        # order so that each quad is CCW from outside regardless of direction of x
        if east:
            xa, xb, ta, tb, la, lb = xb, xa, tb, ta, lb, la
        # top surface (rises towards the peak)
        m.quad('roof', (xa, SY0, ta), (xb, SY0, tb), (xb, SY1, tb), (xa, SY1, ta))
        # north fascia (faces +y)
        m.quad('wall', (xb, SY1, lb), (xa, SY1, la), (xa, SY1, ta), (xb, SY1, tb))
        # south fascia (faces -y)
        m.quad('wall', (xa, SY0, la), (xb, SY0, lb), (xb, SY0, tb), (xa, SY0, ta))
        # soffit (faces down)
        m.quad('soffit', (xa, SY0, la), (xa, SY1, la), (xb, SY1, lb), (xb, SY0, lb))
    # outer end (low edge) and peak end (high edge)
    for x, (t, l), outward in ((xo, P[0], 1 if east else -1), (xp, P[-1], -1 if east else 1)):
        if outward > 0:
            m.quad('wall', (x, SY0, l), (x, SY1, l), (x, SY1, t), (x, SY0, t))
        else:
            m.quad('wall', (x, SY1, l), (x, SY0, l), (x, SY0, t), (x, SY1, t))
    # projecting lip along the fascia bottom (light band in the photos)
    for y0, nrm in ((SY1, (0, 1)), (SY0, (0, -1))):
        a, b = ((xp, y0), (xo, y0)) if (nrm[1] > 0) == east else ((xo, y0), (xp, y0))
        F = m.wall(a, b, nrm, z0=0)
        L = F.L
        for k in range(N):
            s0, s1 = L * k / N, L * (k + 1) / N
            t0 = (k / N) if a[0] == xo else 1 - k / N
            t1 = ((k + 1) / N) if a[0] == xo else 1 - (k + 1) / N
            z0, z1 = prof(sh, t0)[1], prof(sh, t1)[1]
            F.q('trim', (s0, z0, -0.35), (s1, z1, -0.35), (s1, z1 + 0.6, -0.35), (s0, z0 + 0.6, -0.35))
            F.q('trim', (s0, z0, 0), (s1, z1, 0), (s1, z1, -0.35), (s0, z0, -0.35))
    # ribbed metal skylight strip along the high edge, raised over the shell top (photos + satellite)
    sw = sh['strip']
    t_s = 1 - sw / abs(xo - xp)
    xs0 = xo + (xp - xo) * t_s
    z_s0, z_s1 = prof(sh, t_s)[0] + 0.3, sh['top_peak'] + 1.2
    lo, hi = (xp, xs0) if east else (xs0, xp)
    ylo, yhi = SY0 + 1.5, SY1 - 1.5
    zl, zh = (z_s1, z_s0) if east else (z_s0, z_s1)
    m.quad('metal', (lo, ylo, zl), (hi, ylo, zh), (hi, yhi, zh), (lo, yhi, zl))
    for y, s in ((ylo, -1), (yhi, 1)):
        base_l = prof(sh, 1.0)[0] if east else prof(sh, t_s)[0]
        base_h = prof(sh, t_s)[0] if east else prof(sh, 1.0)[0]
        if s > 0:
            m.quad('metal', (hi, y, base_h), (lo, y, base_l), (lo, y, zl), (hi, y, zh))
        else:
            m.quad('metal', (lo, y, base_l), (hi, y, base_h), (hi, y, zh), (lo, y, zl))
    pk = xp
    xe = xs0
    if east:
        m.quad('metal', (pk, yhi, prof(sh, 1)[0]), (pk, ylo, prof(sh, 1)[0]), (pk, ylo, z_s1), (pk, yhi, z_s1))
    else:
        m.quad('metal', (pk, ylo, prof(sh, 1)[0]), (pk, yhi, prof(sh, 1)[0]), (pk, yhi, z_s1), (pk, ylo, z_s1))
    if lod >= 1:                         # standing seams: thin dark strips lying on the sloped strip
        nrib = int((yhi - ylo) / 2.5)
        for r in range(1, nrib):
            y = ylo + (yhi - ylo) * r / nrib
            m.quad('soffit', (lo, y - 0.12, zl + 0.06), (hi, y - 0.12, zh + 0.06),
                   (hi, y + 0.12, zh + 0.06), (lo, y + 0.12, zl + 0.06))

    # glazed hall under the shell, set back from the lip (dark under the cantilever in the photos)
    inset_out, inset_y = 11.0, 3.0
    hx0, hx1 = sorted((xo + (-inset_out if east else inset_out), xp))
    hall = Polygon([(hx0, SY0 + inset_y), (hx1, SY0 + inset_y), (hx1, SY1 - inset_y), (hx0, SY1 - inset_y)])
    zl_min = min(sh['lip_out'], sh['lip_peak']) - 0.2
    m.prism('soffit', hall, PODIUM, zl_min)
    for e in m.edges(hall):
        F = m.wall(e['a'], e['b'], e['n'], z0=PODIUM)
        if e['faces'] in ('N', 'S'):
            curtain_wall(F, 0.5, F.L - 0.5, [PODIUM + 0.2, PODIUM + 3.4, zl_min - 0.3],
                         spandrel=0.6, mullion_pitch=2.0, role='spandrel')

# the gap between the shells: a tall recessed slot (dark in the photos), closed by a plain wall
gap = Polygon([(GAP_W, SY0 + 2), (GAP_E, SY0 + 2), (GAP_E, SY1 - 2), (GAP_W, SY1 - 2)])
m.prism('soffit', gap, PODIUM, 21.0, top='roof_flat')
for y in (SY0, SY1):
    m.box('wall', GAP_W + 0.5, y + (1.0 if y == SY0 else -1.0), 1.0, 1.0, PODIUM, 10.0)
    m.box('wall', GAP_E - 0.5, y + (1.0 if y == SY0 else -1.0), 1.0, 1.0, PODIUM, 10.5)

m.save()
