"""Facade primitives (true openings with reveals, frames, surrounds, sills, balconies, cornices) and the bay layout
that dresses one wall plane from a resolved facade config.

Hole tuple: (s0, s1, z0, zs, arched) - an opening from s0 to s1 along the wall and z0 to zs high; an arched hole
ends in a half circle above zs.
"""
import math

DETAIL = {'high': 2, 'medium': 1, 'low': 0}


# ======================================================================================================================
# selectors

def pick(selector, k, n):
    """Does bay / floor k (0-based, n in total) match a selector?
    selector: 'all' | 'none' | 'center' | 'ends' | 'odd' | 'even' | 'every N' | 'every N from K' | [ints] (negative
    counts from the end) | 'A-B' range."""
    if selector is None or selector == 'none' or n <= 0:
        return False
    if selector is True or selector == 'all':
        return True
    if isinstance(selector, int):
        selector = [selector]
    if isinstance(selector, list):
        return any((i if i >= 0 else n + i) == k for i in selector)
    s = str(selector).strip().lower()
    if s == 'center':
        return k == n // 2 or (n % 2 == 0 and k == n // 2 - 1)
    if s == 'ends':
        return k == 0 or k == n - 1
    if s == 'inner':
        return 0 < k < n - 1
    if s == 'odd':
        return k % 2 == 1
    if s == 'even':
        return k % 2 == 0
    if s.startswith('every'):
        w = s.split()
        step = int(w[1])
        off = int(w[3]) if len(w) >= 4 else 0
        return k % step == off % step
    if '-' in s:
        a, b = s.split('-', 1)
        return int(a) <= k <= int(b)
    raise ValueError(f'unknown selector {selector!r}')


def floor_pick(selector, j, floors):
    """Floors: j = 0 is the ground floor. 'upper' = 1..top, 'top' = last, negative ints count from the top."""
    if selector in ('upper', 'all_upper'):
        return j >= 1
    if selector == 'top':
        return j == floors - 1
    if selector == 'all':
        return True
    return pick(selector, j, floors)


def bays_in(s0, s1, pitch, count=None):
    L = s1 - s0
    n = count if count else int(L // pitch)
    if n < 1:
        return []
    p = L / n if count else pitch
    pad = (L - n * p) / 2
    return [s0 + pad + p * (k + 0.5) for k in range(n)]


# ======================================================================================================================
# openings

def top_of(h):
    return h[3] + (h[1] - h[0]) / 2 if h[4] else h[3]


def arc_pts(c, r, zs, n=8):
    return [(c + r * math.cos(math.pi * k / n), zs + r * math.sin(math.pi * k / n)) for k in range(n + 1)]


def wall_holes(F, m, s0, s1, z0, z1, holes, d=0.0):
    """Wall rectangle s0..s1 x z0..z1 with the holes cut out (rectangle grid; arch spandrels filled)."""
    hs = [h for h in holes if h[1] > s0 + 1e-6 and h[0] < s1 - 1e-6 and h[2] < z1 - 1e-6 and top_of(h) > z0 + 1e-6]
    xs = sorted({s0, s1, *[min(max(v, s0), s1) for h in hs for v in (h[0], h[1])]})
    zs = sorted({z0, z1, *[min(max(v, z0), z1) for h in hs for v in (h[2], top_of(h))]})
    for za, zb in zip(zs, zs[1:]):
        run = None
        for xa, xb in zip(xs, xs[1:]):
            xc, zc = (xa + xb) / 2, (za + zb) / 2
            if any(h[0] < xc < h[1] and h[2] < zc < top_of(h) for h in hs):
                if run:
                    F.rect(m, run[0], run[1], za, zb, d)
                    run = None
            else:
                run = [run[0] if run else xa, xb]
        if run:
            F.rect(m, run[0], run[1], za, zb, d)
    for a, b, za, zsp, arched in hs:
        if not arched:
            continue
        r, c, top = (b - a) / 2, (a + b) / 2, top_of((a, b, za, zsp, arched))
        pts = arc_pts(c, r, zsp)
        for (p0, p1) in zip(pts, pts[1:]):
            if min(top, z1) > max(p0[1], p1[1]) - 1e-6:
                F.q(m, (p0[0], p0[1], d), (p1[0], p1[1], d), (p1[0], top, d), (p0[0], top, d))


def reveal(F, h, depth, m='reveal', sill=True):
    a, b, za, zs, arched = h
    F.q(m, (a, za, 0), (a, za, depth), (a, zs, depth), (a, zs, 0))
    F.q(m, (b, za, 0), (b, zs, 0), (b, zs, depth), (b, za, depth))
    if sill:
        F.q(m, (a, za, 0), (b, za, 0), (b, za, depth), (a, za, depth))
    if arched:
        pts = arc_pts((a + b) / 2, (b - a) / 2, zs)
        for (s0, z0), (s1, z1) in zip(pts, pts[1:]):
            F.q(m, (s0, z0, 0), (s1, z1, 0), (s1, z1, depth), (s0, z0, depth))
    else:
        F.q(m, (a, zs, 0), (a, zs, depth), (b, zs, depth), (b, zs, 0))


def glazing(F, h, depth, frame='frame', glass='glass', mull=True, transom=True, bar=0.07):
    a, b, za, zs, arched = h
    dg, df = depth, depth - 0.03
    if arched:
        c, r = (a + b) / 2, (b - a) / 2
        F.rect(glass, a, b, za, zs, dg)
        pts = arc_pts(c, r, zs)
        for (s0, z0), (s1, z1) in zip(pts, pts[1:]):
            F.t3(glass, (c, zs, dg), (s0, z0, dg), (s1, z1, dg))
            F.q(frame, (s0, z0, df), (s1, z1, df), (s1 + (c - s1) * bar / r, zs + (z1 - zs) * (1 - bar / r), df),
                (s0 + (c - s0) * bar / r, zs + (z0 - zs) * (1 - bar / r), df))
        F.rect(frame, a, a + bar, za, zs, df)
        F.rect(frame, b - bar, b, za, zs, df)
        F.rect(frame, a, b, za, za + bar, df)
        if transom:
            F.rect(frame, a, b, zs - bar / 2, zs + bar / 2, df)
        if mull:
            F.rect(frame, c - bar / 2, c + bar / 2, za, zs + r - bar, df)
        return
    F.rect(glass, a, b, za, zs, dg)
    F.rect(frame, a, a + bar, za, zs, df)
    F.rect(frame, b - bar, b, za, zs, df)
    F.rect(frame, a, b, za, za + bar, df)
    F.rect(frame, a, b, zs - bar, zs, df)
    if mull and b - a > 0.75:
        F.rect(frame, (a + b) / 2 - bar / 2, (a + b) / 2 + bar / 2, za, zs, df)
    if transom and zs - za > 1.4:
        zt = zs - (zs - za) * 0.28
        F.rect(frame, a, b, zt - bar / 2, zt + bar / 2, df)


def surround(F, h, m='trim', w=0.16, proj=0.05, hood=False, key=False):
    a, b, za, zs, arched = h
    F.slab(m, a - w, a, za - 0.02, zs, proj, top=not arched)
    F.slab(m, b, b + w, za - 0.02, zs, proj, top=not arched)
    if arched:
        c, r = (a + b) / 2, (b - a) / 2
        pi, po = arc_pts(c, r, zs), arc_pts(c, r + w, zs)
        for k in range(len(pi) - 1):
            F.q(m, (pi[k][0], pi[k][1], -proj), (pi[k + 1][0], pi[k + 1][1], -proj),
                (po[k + 1][0], po[k + 1][1], -proj), (po[k][0], po[k][1], -proj))
            F.q(m, (po[k][0], po[k][1], -proj), (po[k + 1][0], po[k + 1][1], -proj),
                (po[k + 1][0], po[k + 1][1], 0), (po[k][0], po[k][1], 0))
        if key:
            F.slab(m, c - 0.14, c + 0.14, zs + r - 0.05, zs + r + w + 0.12, proj + 0.05, top=True, bottom=True)
    else:
        F.slab(m, a - w, b + w, zs, zs + w, proj, top=True, bottom=True)
        if hood:
            F.slab(m, a - w - 0.12, b + w + 0.12, zs + w, zs + w + 0.12, proj + 0.12, top=True, bottom=True)


def sill(F, h, m='trim', proj=0.12):
    a, b, za, zs, arched = h
    F.slab(m, a - 0.1, b + 0.1, za - 0.08, za, proj, top=True, bottom=True)


def window(F, h, cfg, lod, front=True, sl=True, depth=None):
    depth = depth if depth is not None else cfg.get('reveal_depth', 0.22)
    reveal(F, h, depth)
    glazing(F, h, depth, mull=cfg.get('mullion', True) and lod >= 1, transom=cfg.get('transom', True) and lod >= 2,
            frame='frame', glass='glass')
    if cfg.get('surrounds') and (front or cfg.get('surrounds_all')):
        surround(F, h, hood=cfg.get('hoods', False) and lod >= 1, key=lod >= 2)
    if sl and cfg.get('sills', True) and lod >= 1:
        sill(F, h, m='trim' if cfg.get('surrounds') else 'sill')


# ======================================================================================================================
# balconies

def balusters(F, s0, s1, z0, h, d, lod, m='balcony', pitch=0.26):
    """A row of balusters (turned at high detail, square posts below) with plinth and hand rail."""
    F.slab(m, s0, s1, z0, z0 + 0.12, 0.24, d0=d + 0.12, top=True)
    F.slab(m, s0 - 0.04, s1 + 0.04, z0 + h - 0.1, z0 + h, 0.28, d0=d + 0.14, top=True, bottom=True)
    if lod == 0:
        F.slab(m, s0, s1, z0 + 0.12, z0 + h - 0.1, 0.1, d0=d + 0.05, sides=(False, False))
        return
    n = max(2, int((s1 - s0) / (pitch if lod >= 2 else pitch * 1.5)))
    for k in range(n):
        s = s0 + (k + 0.5) * (s1 - s0) / n
        if lod >= 2:
            x, y = F.at(s, d)
            F.mesh.lathe(m, x, y, z0 + 0.12, z0 + h - 0.1, 0.07,
                         [(0, 1.0), (0.15, 0.6), (0.45, 1.05), (0.7, 0.55), (0.88, 1.0), (1.0, 1.0)], n=5)
        else:
            F.slab(m, s - 0.05, s + 0.05, z0 + 0.12, z0 + h - 0.1, 0.1, d0=d + 0.05)


def stone_balcony(F, s0, s1, z0, lod, dep=0.95):
    F.slab('balcony', s0, s1, z0 - 0.22, z0, dep, top=True, bottom=True)
    if lod >= 1:
        for s in (s0 + 0.25, s1 - 0.25):
            F.slab('balcony', s - 0.12, s + 0.12, z0 - 0.75, z0 - 0.22, dep * 0.8, bottom=True)
    balusters(F, s0 + 0.08, s1 - 0.08, z0, 0.95, -dep + 0.15, lod)
    for s in (s0 + 0.02, s1 - 0.14):
        F.slab('balcony', s, s + 0.12, z0, z0 + 0.95, dep - 0.05, top=True)


def iron_rail(F, s0, s1, z0, d, lod, h=1.0, sides=True, dep=0.0):
    F.slab('railing', s0, s1, z0 + h - 0.05, z0 + h, 0.05, d0=d + 0.05, top=True, bottom=True)
    F.slab('railing', s0, s1, z0 + 0.08, z0 + 0.12, 0.04, d0=d + 0.04)
    step = 0.14 if lod >= 2 else 0.22
    if lod == 0:
        F.rect('railing', s0, s1, z0 + 0.12, z0 + h - 0.05, d + 0.02)
    else:
        n = max(2, int((s1 - s0) / step))
        for k in range(n + 1):
            s = s0 + k * (s1 - s0) / n
            F.slab('railing', s - 0.012, s + 0.012, z0, z0 + h, 0.025, d0=d + 0.025, sides=(False, False))
    if sides and dep > 0:
        for s in (s0, s1):
            F.q('railing', (s, z0 + h - 0.05, d), (s, z0 + h - 0.05, 0), (s, z0 + h, 0), (s, z0 + h, d))
            if lod >= 1:
                for k in range(1, 4):
                    dd = d * k / 4
                    F.q('railing', (s, z0, dd - 0.012), (s, z0, dd + 0.012), (s, z0 + h, dd + 0.012), (s, z0 + h, dd - 0.012))


def iron_balcony(F, s0, s1, z0, lod, dep=0.9):
    F.slab('balcony', s0, s1, z0 - 0.18, z0, dep, top=True, bottom=True)
    if lod >= 1:
        for s in (s0 + 0.3, s1 - 0.3):
            F.slab('balcony', s - 0.1, s + 0.1, z0 - 0.6, z0 - 0.18, dep * 0.7, bottom=True)
    iron_rail(F, s0 + 0.03, s1 - 0.03, z0, -dep + 0.05, lod, dep=dep)


def juliet(F, s0, s1, z0, lod):
    """A french-window rail across the opening (no slab)."""
    F.slab('balcony', s0 - 0.05, s1 + 0.05, z0 - 0.1, z0, 0.25, top=True, bottom=True)
    iron_rail(F, s0, s1, z0, -0.2, lod, h=0.9, sides=False)


def soviet_balcony(F, s0, s1, z0, lod, dep=1.1, glazed=False):
    F.slab('balcony', s0, s1, z0 - 0.16, z0, dep, top=True, bottom=True)
    F.slab('balcony_panel', s0, s1, z0, z0 + 1.05, 0.08, d0=-dep + 0.08, top=True)
    for s in (s0, s1 - 0.06):
        F.slab('balcony_panel', s, s + 0.06, z0, z0 + 1.05, dep - 0.08, top=True)
    if glazed:
        top = z0 + 2.55
        F.slab('balcony', s0, s1, top, top + 0.1, dep, top=True, bottom=True)
        g = -dep + 0.05
        F.rect('glass', s0, s1, z0 + 1.05, top, g)
        for s in [s0 + (s1 - s0) * k / 3 for k in range(4)]:
            F.slab('frame', max(s0, s - 0.03), min(s1, s + 0.03), z0 + 1.05, top, 0.04, d0=g, sides=(False, False))
        for s in (s0 + 0.01, s1 - 0.01):
            F.q('glass', (s, z0 + 1.05, g), (s, z0 + 1.05, 0), (s, top, 0), (s, top, g))


def glass_balcony(F, s0, s1, z0, lod, dep=1.2):
    F.slab('balcony', s0, s1, z0 - 0.2, z0, dep, top=True, bottom=True)
    F.rect('glass_rail', s0, s1, z0, z0 + 1.05, -dep + 0.04)
    for s in (s0, s1):
        F.q('glass_rail', (s, z0, -dep + 0.04), (s, z0, 0), (s, z0 + 1.05, 0), (s, z0 + 1.05, -dep + 0.04))
    F.slab('railing', s0, s1, z0 + 1.02, z0 + 1.07, 0.06, d0=-dep + 0.07, top=True)


# ======================================================================================================================
# horizontal elements

def band(F, s0, s1, z0, z1, proj, ext, m='trim'):
    """A horizontal moulding; ext = (left, right) extension factors (+1 convex corner, -1 reflex, 0 mid-wall)."""
    F.slab(m, s0 - ext[0] * proj, s1 + ext[1] * proj, z0, z1, proj, sides=(ext[0] <= 0, ext[1] <= 0), top=True, bottom=True)


def cornice_classic(F, s0, s1, z_top, depth, ext, lod, m='trim', modillion_pitch=None):
    """Frieze band, bed moulding, modillions, corona, cymatium; z_top is the top of the crown."""
    z = z_top - depth
    e0, e1 = ext
    band(F, s0, s1, z, z + 0.14 * depth, 0.08 * depth, ext, m)
    band(F, s0, s1, z + 0.55 * depth, z + 0.66 * depth, 0.18 * depth, ext, m)
    if lod >= 1:
        pitch = modillion_pitch or (0.62 if lod >= 2 else 1.1)
        a, b = s0 + 0.15 - e0 * 0.5 * depth, s1 - 0.15 + e1 * 0.5 * depth
        n = max(1, int((b - a) / pitch))
        for k in range(n):
            s = a + (k + 0.5) * (b - a) / n
            F.slab(m, s - 0.08, s + 0.08, z + 0.66 * depth, z + 0.8 * depth, 0.55 * depth, top=False, bottom=True)
    band(F, s0, s1, z + 0.8 * depth, z + 0.92 * depth, 0.65 * depth, ext, m)
    band(F, s0, s1, z + 0.92 * depth, z_top, 0.75 * depth, ext, m)


def cornice_simple(F, s0, s1, z_top, depth, ext, m='trim'):
    band(F, s0, s1, z_top - depth * 0.45, z_top, depth * 0.6, ext, m)
    band(F, s0, s1, z_top - depth, z_top - depth * 0.45, depth * 0.25, ext, m)


# ======================================================================================================================
# ground floor pieces

def shop(F, h, lod, awning=None):
    a, b, za, zs, ar = h
    reveal(F, h, 0.3)
    if ar:
        glazing(F, h, 0.3, frame='shop_frame', glass='shop_glass', mull=True)
    else:
        F.rect('shop_glass', a, b, za, zs, 0.3)
        for s0, s1, z0, z1 in ((a, a + 0.09, za, zs), (b - 0.09, b, za, zs), (a, b, za, za + 0.1), (a, b, zs - 0.09, zs)):
            F.rect('shop_frame', s0, s1, z0, z1, 0.27)
        if lod >= 1 and zs - za > 2.0:
            F.rect('shop_frame', a, b, zs - 0.75, zs - 0.68, 0.27)
            F.rect('shop_frame', (a + b) / 2 - 0.035, (a + b) / 2 + 0.035, za, zs - 0.7, 0.27)
    if awning:
        z = top_of(h) + 0.15
        F.q('awning', (a - 0.1, z, 0), (b + 0.1, z, 0), (b + 0.1, z - 0.55, -1.1), (a - 0.1, z - 0.55, -1.1))
        F.q('awning', (a - 0.1, z - 0.55, -1.1), (b + 0.1, z - 0.55, -1.1), (b + 0.1, z - 0.8, -1.1), (a - 0.1, z - 0.8, -1.1))
        for s in (a - 0.1, b + 0.1):
            F.t3('awning', (s, z, 0), (s, z - 0.55, -1.1), (s, z - 0.8, -1.1))


def door(F, h, lod, portal=False, canopy=False):
    a, b, za, zs, ar = h
    reveal(F, h, 0.3)
    if ar:
        glazing(F, h, 0.3, frame='door', glass='door', mull=True)
    else:
        F.rect('door', a, b, za, zs, 0.3)
        F.rect('reveal_dark', (a + b) / 2 - 0.02, (a + b) / 2 + 0.02, za, zs, 0.29)
        if lod >= 1:
            for zz in (za + 0.9, za + 1.9):
                if zz + 0.04 < zs:
                    F.rect('reveal_dark', a + 0.1, b - 0.1, zz, zz + 0.04, 0.29)
    if za > 0.05:
        F.slab('step', a - 0.3, b + 0.3, 0.0, za, 0.45, top=True)
    if portal:
        surround(F, h, m='trim', w=0.26, proj=0.1, hood=lod >= 1)
    if canopy:
        z = top_of(h) + 0.25
        F.slab('canopy', a - 0.5, b + 0.5, z, z + 0.14, 1.3, top=True, bottom=True)
        if lod >= 1:
            for s in (a - 0.35, b + 0.35):
                F.slab('canopy', s - 0.05, s + 0.05, 0.0, z, 0.1, d0=-1.15)


def rustication(F, s0, s1, z0, z1, m='wall_ground', step=0.5):
    """Horizontal grooves (thin dark lines) on a rusticated ground floor."""
    z = z0 + step
    while z < z1 - 0.1:
        F.rect('reveal_dark', s0, s1, z - 0.025, z + 0.025, -0.004)
        z += step
