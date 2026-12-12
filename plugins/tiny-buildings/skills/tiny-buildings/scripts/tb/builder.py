"""spec.json -> Mesh. Deterministic: the same spec and osm.json always give the same model."""
import json
import math
import re
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, shape
from shapely.strtree import STRtree

from . import facade as fc
from . import roofs
from .geo import clean_polygon, compass, edges, ngon, rect_polygon, street_edge, edge_ends
from .mesh import Face, Mesh
from .presets import BASE_COLOURS, FACADE, PART, derive_colours, merge

OTHER_SIDE = {  # what changes on a facade that does not face a street, unless the spec says otherwise
    'classic': {'surrounds': False, 'hoods': False, 'ground': {'style': 'windows', 'door_style': 'door'}},
    'stalinist': {'surrounds': False, 'hoods': False, 'ground': {'style': 'windows', 'door_style': 'door', 'rusticated': False}},
    'soviet_panel': {},
    'modern_glass': {'ground': {'style': 'glass', 'doors': 'none'}},
    'house': {'ground': {'doors': 'none'}},
    'tower': {'ground': {'doors': 'none'}},
    'church': {'ground': {'doors': 'none'}},
}


class SpecError(Exception):
    pass


# ======================================================================================================================
# inputs

def load_osm(spec, spec_dir):
    ref = spec.get('osm')
    if not ref:
        return None
    p = Path(ref)
    if not p.is_absolute():
        p = spec_dir / p
    if not p.exists():
        raise SpecError(f'osm: file {p} not found (run fetch_osm.py first)')
    return json.loads(p.read_text())


def osm_ring(osm, ident):
    if osm is None:
        raise SpecError(f'footprint {ident!r} needs "osm": "osm.json" in the spec')
    if ident in ('osm', osm['target']['id']):
        el = osm['target']
    else:
        el = next((e for e in osm.get('parts', []) + osm.get('neighbours', []) if e['id'] == ident), None)
        if el is None:
            raise SpecError(f'footprint {ident!r}: no such element in osm.json (target, parts, neighbours)')
    return Polygon(el['rings'][0], el['rings'][1:])


def footprint(part, osm, done):
    f = part.get('footprint', 'osm')
    if isinstance(f, str):
        if f.startswith('part:'):
            pid = f[5:]
            if pid not in done:
                raise SpecError(f'footprint {f!r}: part {pid!r} must come earlier in "parts"')
            poly = done[pid]
        else:
            poly = osm_ring(osm, f[4:] if f.startswith('osm:') else f)
    elif 'ref' in f:
        poly = footprint({'footprint': f['ref']}, osm, done)
    elif 'ring' in f:
        poly = Polygon(f['ring'])
    elif 'rect' in f:
        r = f['rect']
        poly = rect_polygon(r['center'][0], r['center'][1], r['size'][0], r['size'][1], r.get('angle', 0))
    elif 'circle' in f:
        c = f['circle']
        poly = ngon(c['center'][0], c['center'][1], c['radius'], c.get('sides', 24), c.get('rotate', 0))
    else:
        raise SpecError(f'footprint {f!r}: use "osm", "osm:way/ID", "part:ID", {{"ref"}}, {{"ring"}}, {{"rect"}} or {{"circle"}}')
    if isinstance(f, dict) and f.get('clip'):
        poly = poly.intersection(footprint({'footprint': f['clip']}, osm, done))
    if isinstance(f, dict) and f.get('subtract'):
        for s in f['subtract']:
            poly = poly.difference(footprint({'footprint': s}, osm, done))
    inset = part.get('inset', 0)
    if inset:
        poly = poly.buffer(-inset, join_style='mitre')
    if poly.is_empty or poly.area < 1:
        raise SpecError(f'part {part.get("id")}: footprint is empty after clip/inset')
    return poly


# ======================================================================================================================
# helpers

def levels(P):
    n = P['floors']
    if P.get('floor_heights'):
        hs = list(P['floor_heights'])
        if len(hs) != n:
            raise SpecError(f'part {P["id"]}: floor_heights has {len(hs)} values for {n} floors')
    else:
        hs = [P['ground_floor_height']] + [P['floor_height']] * (n - 1)
    z = [0.0]
    for h in hs:
        z.append(z[-1] + h)
    return z


NOT_WALLS = {'roof', 'canopy', 'carport', 'kiosk', 'shelter', 'bus_stop', 'construction', 'ruins', 'bridge', 'grandstand'}


def blocks_walls(nb):
    """Does a neighbouring OSM building stand against our walls (a party wall), or is it a canopy / kiosk / bridge?"""
    t = nb.get('tags', {})
    if t.get('building') in NOT_WALLS or (nb.get('min_height') or 0) > 0.5:
        return False
    return Polygon(nb['rings'][0]).area >= 12


def runs_on(a, b, n, blockers, step=0.25):
    """[(s0, s1, lo, kind)]: spans of the wall and what hides them (kind 'own' / 'nb' / None, lo = its height)."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    seg = LineString([a, b]).buffer(1.0)
    near = [bl for bl in blockers if bl[0].intersects(seg)]
    k = max(1, int(L / step))
    vals = []
    for i in range(k):
        s = (i + 0.5) * L / k
        p = Point(a[0] + t[0] * s + n[0] * 0.4, a[1] + t[1] * s + n[1] * 0.4)
        h, kind = 0.0, None
        for poly, height, kd in near:
            if height > h and poly.contains(p):
                h, kind = height, kd
        vals.append((h, kind))
    runs = []
    for i, (h, kind) in enumerate(vals):
        s0, s1 = i * L / k, (i + 1) * L / k
        if runs and runs[-1][3] == kind and abs(runs[-1][2] - h) < 1e-6:
            runs[-1][1] = s1
        else:
            runs.append([s0, s1, h, kind])
    merged = []
    for r in runs:
        if merged and r[1] - r[0] < 0.8:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    if len(merged) > 1 and merged[0][1] - merged[0][0] < 0.8:
        merged[1][0] = merged[0][0]
        merged.pop(0)
    return [tuple(r) for r in merged]


def corner_signs(poly):
    """+1 for a convex vertex, -1 for a reflex one, by ring vertex index."""
    pts = list(poly.exterior.coords)[:-1]
    out = []
    for i in range(len(pts)):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
        cr = (p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])
        out.append(1 if cr > 0 else -1)
    return out


# ======================================================================================================================
# one wall

def openings(F, C, P, lev, runs, L, ctx):
    """[(kind, hole, extra)] for one wall from its facade config C."""
    floors = P['floors']
    gf = lev[1]
    kind = C['kind']
    ops = []
    if kind == 'blank' or L < 1.6:
        return ops, []
    pitch = C['bay_width']
    marg = min(C.get('margin', 0.6), L / 4)
    cs = fc.bays_in(marg, L - marg, pitch, C.get('bay_count'))
    if C.get('bay_count') and cs:
        pitch = (L - 2 * marg) / len(cs)
    nk = len(cs)
    W = C['window']
    G = C['ground']
    party = P.get('party_walls', 'blank')
    spans_done = set()
    for k, c in enumerate(cs):
        if fc.pick(C.get('blank_bays', 'none'), k, nk):
            continue
        half = min(pitch / 2 - 0.05, max(W['w'] / 2 + 0.25, 0.9))
        run = next((r for r in runs if r[0] - 1e-6 <= c - half and c + half <= r[1] + 1e-6), None)
        if run is None:
            continue
        lo = 0.0
        if run[3] == 'nb':
            if party != 'windows':
                continue
            lo = run[2]
        elif run[3] == 'own':
            lo = run[2]
        for j in range(floors):
            z, top = lev[j], lev[j + 1]
            if z < lo - 0.1:
                continue
            if fc.floor_pick(C.get('blank_floors', 'none'), j, floors) if C.get('blank_floors') else False:
                continue
            if j == 0:
                st = G.get('style', 'windows')
                is_door = fc.pick(G.get('doors', 'none'), k, nk)
                if is_door:
                    dw = G.get('door_w', 1.6 if G.get('door_style') == 'portal' else 1.3)
                    zb = 0.15 if G.get('plinth', 0.45) < 0.6 else min(G.get('plinth', 0.45), 1.2)
                    ops.append(('door', (c - dw / 2, c + dw / 2, zb, min(zb + G.get('door_h', 2.6), gf - 0.5), G.get('arched_doors', False)), G.get('door_style', 'door')))
                elif st == 'shops':
                    w = min(G.get('shop_w', 2.6), pitch - 0.6)
                    ar = G.get('arched_shops', False)
                    zs = gf - 0.6 - (w / 2 if ar else 0.15)
                    ops.append(('shop', (c - w / 2, c + w / 2, G.get('plinth', 0.45), zs, ar), None))
                elif st == 'glass':
                    w = pitch - 0.25
                    ops.append(('shop', (c - w / 2, c + w / 2, max(0.1, G.get('plinth', 0.0)), gf - 0.5, False), None))
                elif st == 'arcade':
                    w = pitch - G.get('pier', 0.9)
                    ops.append(('arcade', (c - w / 2, c + w / 2, 0.0, gf - 0.5 - w / 2, True), None))
                elif st == 'windows':
                    gw = merge(W, G.get('window', {}))
                    zb = max(gw['sill'], G.get('plinth', 0.45) + 0.5)
                    zt = min(zb + gw['h'], gf - 0.3)
                    if zt - zb > 0.6:
                        ar = gw.get('shape') == 'arch'
                        ops.append(('win', (c - gw['w'] / 2, c + gw['w'] / 2, zb, zt - (gw['w'] / 2 if ar else 0), ar), gw))
                continue
            Wj, Cj = W, C
            for ov in C.get('floor_overrides', []):
                if fc.floor_pick(ov.get('floors'), j, floors) and fc.pick(ov.get('bays', 'all'), k, nk):
                    Cj = merge(Cj, {x: y for x, y in ov.items() if x not in ('floors', 'bays')})
                    Wj = merge(Wj, ov.get('window', {}))
            if Cj.get('blank'):
                continue
            bal = None
            for rule in C.get('balconies', []):
                if fc.floor_pick(rule.get('floors', 'upper'), j, floors) and fc.pick(rule.get('bays', 'all'), k, nk):
                    if rule.get('street_only') and not ctx['street']:
                        continue
                    bal = rule
            fl = top - z
            if bal and bal['style'] != 'juliet':
                dw = bal.get('door_w', 1.2)
                width = bal.get('width', 1)
                if width == 'span':
                    key = (run[0], j)
                    ext = None if key in spans_done else (run[0] + 0.25, run[1] - 0.25)
                    spans_done.add(key)
                else:
                    bw = pitch * width - 0.5
                    ext = (c - bw / 2, c + bw / 2)
                ops.append(('bal', (c - dw / 2, c + dw / 2, z + 0.05, z + min(2.45, fl - 0.45), False), (bal, ext, Cj)))
                continue
            ww, wh, ws = Wj['w'], Wj['h'], Wj['sill']
            if bal:                          # juliet: a french window down to the floor with a rail
                ws, wh = 0.12, min(fl - 0.55, wh + Wj['sill'] - 0.12)
            ar = Wj.get('shape') == 'arch'
            zt = z + min(ws + wh, fl - 0.3)
            ops.append(('win', (c - ww / 2, c + ww / 2, z + ws, zt - (ww / 2 if ar else 0), ar),
                        merge(Cj, {'window': Wj, 'juliet': bool(bal)})))
    return ops, cs


def dress_wall(mesh, F, C, P, lev, runs, ext_ab, ctx, lod):
    L = F.L
    E = lev[-1]
    gf = lev[1]
    G = C['ground']
    plinth_h = G.get('plinth', 0.45)
    kind = C['kind']
    ops, bays = openings(F, C, P, lev, runs, L, ctx)
    holes = [h for _, h, _ in ops]
    curtain = kind in ('curtain', 'ribbon')
    for s0, s1, lo, bk in runs:
        if bk == 'nb':
            lo = 0.0          # a standalone model: party walls are closed (blank) down to the ground
        if lo >= E - 0.05:
            continue
        lo = max(0.0, lo)
        hs = [h for h in holes if h[0] >= s0 - 1e-6 and h[1] <= s1 + 1e-6]
        ext = (ext_ab[0] if s0 < 1e-3 else 0, ext_ab[1] if s1 > L - 1e-3 else 0)
        if lo < plinth_h:
            fc.wall_holes(F, 'plinth', s0, s1, lo, plinth_h, hs)
        if lo < gf:
            fc.wall_holes(F, 'wall_ground', s0, s1, max(lo, plinth_h), gf, hs)
            if G.get('rusticated') and bk is None:
                fc.rustication(F, s0, s1, max(lo, plinth_h), gf)
        if curtain and bk != 'nb':
            spand = C.get('spandrel_h', 0.9 if kind == 'curtain' else 1.1)
            strips = []
            for j in range(1, P['floors']):
                z0, z1 = lev[j], lev[j + 1]
                if z0 >= lo - 0.05:
                    strips.append((s0 + 0.12, s1 - 0.12, z0 + spand, z1 - (0.0 if kind == 'curtain' else 0.35), False))
            m = 'spandrel' if kind == 'curtain' else 'wall'
            fc.wall_holes(F, m, s0, s1, max(lo, gf), E, strips)
            for h in strips:
                F.rect('glass', h[0], h[1], h[2], h[3], 0.1)
                for k in range(1, 3):
                    F.q('reveal', *[(h[0] if k == 1 else h[1], z, d) for z, d in ((h[2], 0), (h[2], 0.1), (h[3], 0.1), (h[3], 0))])
            mp = C['bay_width'] if kind == 'curtain' else C.get('mullion_pitch', 1.5)
            for s in fc.bays_in(s0, s1, mp):
                for s_ in (s - mp / 2,):
                    if s0 + 0.2 < s_ < s1 - 0.2:
                        F.slab('mullion', s_ - 0.035, s_ + 0.035, max(lo, gf), E, 0.1 + (0.12 if kind == 'curtain' else 0.0), d0=0.1)
        else:
            fc.wall_holes(F, 'wall', s0, s1, max(lo, gf), E, hs)
        # horizontal mouldings
        if bk != 'nb' or lo < gf:
            for b in C.get('bands', []):
                bi = b if b >= 0 else P['floors'] + b
                if 1 <= bi < len(lev) - 1 and lo < lev[bi] - 0.2:
                    zb = lev[bi] + (C['window']['sill'] - 0.1 if b < 0 else 0)
                    fc.band(F, s0, s1, zb - 0.18, zb + 0.04, 0.12 if lod >= 1 else 0.08, ext)
        if C.get('panel_joints') and bk is None:
            for j in range(1, P['floors']):
                F.rect('panel_joint', s0, s1, lev[j] - 0.03, lev[j] + 0.03, -0.006)
            for k in range(len(bays) + 1):
                s = (bays[0] - C['bay_width'] / 2 + k * C['bay_width']) if bays else None
                if s is not None and s0 + 0.1 < s < s1 - 0.1:
                    F.rect('panel_joint', s - 0.03, s + 0.03, max(lo, plinth_h), E, -0.006)
        ctype = P['cornice'].get('type', 'none')
        if ctype != 'none' and lo < E - 0.3:
            d = P['cornice'].get('depth', 1.0)
            if ctype == 'classic':
                fc.cornice_classic(F, s0, s1, E + 0.35 * d, d, ext, lod)
            else:
                fc.cornice_simple(F, s0, s1, E + 0.25 * d, d, ext)
    for kind_, h, x in ops:
        a, b, za, zs, ar = h
        if kind_ == 'shop':
            fc.shop(F, h, lod, awning=G.get('awnings'))
        elif kind_ == 'arcade':
            fc.reveal(F, h, 1.8)
            F.rect('shop_glass', a, b, za, zs + (b - a) / 2, 1.8)
            fc.surround(F, h, w=0.2, proj=0.06, key=lod >= 2)
        elif kind_ == 'door':
            fc.door(F, h, lod, portal=(x == 'portal'), canopy=(x == 'canopy'))
        elif kind_ == 'win':
            cfg = merge(x, x.get('window', {}))
            fc.window(F, h, cfg, lod, front=ctx['street'])
            if x.get('juliet'):
                fc.juliet(F, a - 0.05, b + 0.05, za, lod)
        elif kind_ == 'bal':
            rule, ext, Cj = x
            st = rule['style']
            if st == 'loggia':
                fc.reveal(F, h, 0.25)
                fc.glazing(F, h, 0.25, mull=lod >= 1, transom=False)
                if ext:
                    F.rect('balcony_panel', ext[0], ext[1], za, za + 1.0, -0.02)
                continue
            fc.window(F, h, merge(Cj, {'surrounds': Cj.get('surrounds') and st == 'stone', 'sills': False,
                                        'window': {'mullion': True, 'transom': False}}), lod, front=ctx['street'])
            if ext is None:
                continue
            s0, s1 = ext
            dep = rule.get('depth')
            if st == 'stone':
                fc.stone_balcony(F, s0, s1, za, lod, dep=dep or 0.95)
            elif st == 'iron':
                fc.iron_balcony(F, s0, s1, za, lod, dep=dep or 0.9)
            elif st in ('soviet', 'soviet_glazed'):
                fc.soviet_balcony(F, s0, s1, za, lod, dep=dep or 1.1, glazed=(st == 'soviet_glazed'))
            elif st == 'glass':
                fc.glass_balcony(F, s0, s1, za, lod, dep=dep or 1.3)
    return ops, bays


# ======================================================================================================================
# roofs and dormers

ROOF_FN = {}


def build_roof(mesh, poly, P, base, E, street_flags, bays_by_edge, lod, joined=None):
    R = P['roof']
    t = R.get('type', 'flat')
    top = base + E
    ov = R.get('overhang', 0.0)
    if t == 'custom':                    # the generator adds its own roof
        ROOF_FN[P['id']] = lambda x, y, top=top: top
        return top
    if t in ('flat', 'none'):
        mesh.fill('roof_flat', poly, top)
        ROOF_FN[P['id']] = lambda x, y, top=top: top
        if R.get('parapet', 0) > 0:
            roofs.parapet(mesh, poly, top, R['parapet'], 'parapet', w=R.get('parapet_w', 0.25), m_top='roof_trim')
        return top + R.get('parapet', 0)
    if t in ('hipped', 'pyramid', 'mansard'):
        src = joined if joined is not None else poly
        rp = src.buffer(ov, join_style='mitre') if ov else src
        clip = None
        if joined is not None:
            clip = (poly.buffer(ov, join_style='mitre') if ov else poly).buffer(0.01, join_style='mitre')
        pitch = R.get('pitch', 22 if t == 'hipped' else 40)
        cap = R.get('ridge_height')
        g, bps = roofs.profile(t, pitch, cap=cap, mansard=R if t == 'mansard' else None)
        z0 = top - (math.tan(math.radians(R.get('lower_pitch', 70) if t == 'mansard' else pitch)) * ov)
        if t == 'mansard':
            mesh.fill('roof_flat', poly, top)
        zf = roofs.distance_roof(mesh, rp, z0, g, bps, 'roof', step=R.get('step', 0.35), clip=clip)
        ROOF_FN[P['id']] = zf
        if ov and joined is None:
            roofs.eave_trim(mesh, rp, z0, 'fascia')
            mesh.fill('fascia', rp.difference(poly), z0 - 0.18)
        if R.get('dormers'):
            dormers(mesh, poly, R, top, g, street_flags, bays_by_edge, lod)
        hmax = max(g(d) for d in [0.0, 50.0])
        return top + hmax
    if t in ('gable', 'shed'):
        rp = poly.buffer(ov, join_style='mitre') if ov else poly
        pitch = R.get('pitch', 35)
        zf, *_ = roofs.gable_fn(poly, top, pitch, R.get('ridge', 'long'), shed=(t == 'shed'))
        dz = math.tan(math.radians(pitch)) * ov
        z_roof = (lambda x, y: zf(x, y) - dz)
        roofs.gable_walls(mesh, poly, top, zf, 'wall')
        ROOF_FN[P['id']] = z_roof
        mesh.fill_fn('roof', rp, z_roof)
        if ov:
            for a, b, n in edges(rp):
                za, zb = z_roof(*a), z_roof(*b)
                mesh.quad('fascia', (a[0], a[1], za - 0.18), (b[0], b[1], zb - 0.18), (b[0], b[1], zb), (a[0], a[1], za))
            mesh.fill_fn('fascia', rp.difference(poly), lambda x, y: z_roof(x, y) - 0.18)
        if R.get('dormers'):
            g = lambda d: math.tan(math.radians(pitch)) * d
            dormers(mesh, poly, R, top, g, street_flags, bays_by_edge, lod)
        return max(zf(*p) for p in poly.exterior.coords) + 0.01
    if t in ('dome', 'onion', 'cone'):
        c = poly.centroid
        r = R.get('radius') or min(poly.exterior.distance(c), math.sqrt(poly.area / math.pi))
        h = R.get('height') or {'dome': r, 'onion': 2.2 * r, 'cone': 1.4 * r}[t]
        mesh.fill('roof_flat', poly, top)
        ROOF_FN[P['id']] = lambda x, y, top=top: top
        roofs.lathe_roof(mesh, c.x, c.y, r, top, h, t, 'roof', n=R.get('sides', 16))
        return top + h
    raise SpecError(f'part {P["id"]}: unknown roof type {t!r}')


def dormers(mesh, poly, R, top, g, street_flags, bays_by_edge, lod):
    D = merge({'edges': 'street', 'w': 1.1, 'h': 1.5, 'every': 1, 'style': 'gable'}, R['dormers'] if isinstance(R['dormers'], dict) else {})
    for i, (a, b, n) in enumerate(edges(poly)):
        if D['edges'] == 'street' and not street_flags.get(i):
            continue
        if isinstance(D['edges'], list) and i not in D['edges']:
            continue
        cs = bays_by_edge.get(i) or []
        F0 = Face(mesh, a, b, n)
        for k, c in enumerate(cs):
            if k % D['every']:
                continue
            w, h = D['w'], D['h']
            if c - w / 2 < 1.2 or c + w / 2 > F0.L - 1.2:
                continue
            dormer_at(mesh, a, b, n, c, top, g, w, h, D['style'], lod)


def dormer_at(mesh, a, b, n, c, top, g, w=1.1, h=1.5, style='gable', lod=2):
    """One dormer on the roof slope above wall a-b (outward normal n), centred c metres along the wall; the roof
    rises g(d) above the eave height `top` at a distance d inside the wall line."""
    D = {'style': style}
    zs = 0.35                      # sill above the eave line
    # inset where the roof surface reaches the sill: in front of it the dormer is visible
    lo, hi = 0.0, 20.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if g(mid) < zs else (lo, mid)
    inset = max(0.15, lo - 0.05)
    dlo, dhi = 0.0, 30.0
    for _ in range(40):
        mid = (dlo + dhi) / 2
        dlo, dhi = (mid, dhi) if g(mid) < zs + h + 0.6 else (dlo, mid)
    depth = max(0.8, dlo - inset + 0.2)
    nin = (-n[0], -n[1])
    A = (a[0] + nin[0] * inset, a[1] + nin[1] * inset)
    B = (b[0] + nin[0] * inset, b[1] + nin[1] * inset)
    F = Face(mesh, A, B, n, z0=top)
    s0, s1 = c - w / 2 - 0.22, c + w / 2 + 0.22
    hole = (c - w / 2, c + w / 2, zs + 0.15, zs + h - 0.12 - (w / 2 if D['style'] == 'arch' else 0), D['style'] == 'arch')
    fc.wall_holes(F, 'dormer', s0, s1, zs - 0.1, zs + h, [hole])
    fc.reveal(F, hole, 0.15, m='reveal')
    fc.glazing(F, hole, 0.15, mull=lod >= 1, transom=False)
    for s in (s0, s1):
        F.q('dormer', (s, zs - 0.1, 0), (s, zs - 0.1, depth), (s, zs + h, depth), (s, zs + h, 0))
    if D['style'] == 'flat':
        F.slab('roof_trim', s0 - 0.08, s1 + 0.08, zs + h, zs + h + 0.15, 0.1, top=True, bottom=True)
        F.q('roof_trim', (s0 - 0.08, zs + h + 0.15, 0), (s1 + 0.08, zs + h + 0.15, 0), (s1 + 0.08, zs + h + 0.15, depth), (s0 - 0.08, zs + h + 0.15, depth))
    else:
        pk = zs + h + (s1 - s0) * 0.45
        F.t3('dormer', (s0, zs + h, 0), (s1, zs + h, 0), (c, pk, 0))
        F.q('roof', (s0 - 0.1, zs + h - 0.05, -0.08), (c, pk + 0.04, -0.08), (c, pk + 0.04, depth), (s0 - 0.1, zs + h - 0.05, depth))
        F.q('roof', (c, pk + 0.04, -0.08), (s1 + 0.1, zs + h - 0.05, -0.08), (s1 + 0.1, zs + h - 0.05, depth), (c, pk + 0.04, depth))
        if lod >= 1:
            F.slab('trim', s0 - 0.05, s1 + 0.05, zs + h - 0.08, zs + h, 0.06, top=True, bottom=True)


# ======================================================================================================================
# extras

Z_REF = re.compile(r'^(roof:)?([A-Za-z0-9_-]+?)([+-][0-9]+(?:\.[0-9]+)?)?$')


def z_of(v, tops, x=None, y=None):
    """A height: a number, '<part id>' (its eave height), 'roof:<part id>' (its roof surface here), plus an optional
    offset like '+1.5' or '-0.3'."""
    if isinstance(v, (int, float)):
        return float(v)
    m = Z_REF.match(str(v))
    if not m:
        raise SpecError(f'extra z {v!r}: use a number, "<part id>", "roof:<part id>", optionally with +1.5 / -0.3')
    roof, name, off = m.group(1), m.group(2), float(m.group(3) or 0)
    if roof:
        if name not in ROOF_FN:
            raise SpecError(f'extra z {v!r}: no part {name!r} with a roof')
        return ROOF_FN[name](x, y) + off
    if name not in tops:
        raise SpecError(f'extra z {v!r}: no part or extra with id {name!r}')
    return tops[name] + off


def build_extras(mesh, extras, parts_poly, tops, colours):
    for i, X in enumerate(extras or []):
        t = X.get('type')
        m = X.get('color', {'chimney': 'chimney', 'spire': 'roof', 'cross': 'railing'}.get(t, 'trim'))
        if m.startswith('#'):
            name = f'x{i}_{t}'
            colours[name] = m
            m = name
        at = X.get('at')
        if X.get('at_frac') is not None:
            from .geo import mrr_axes
            pid = X.get('part') or next(iter(parts_poly))
            if pid not in parts_poly:
                raise SpecError(f'extras[{i}]: unknown part {pid!r}')
            ux, uy, c, l0, l1 = mrr_axes(parts_poly[pid])
            fu, fv = X['at_frac']
            at = (c[0] + ux[0] * fu * l0 + uy[0] * fv * l1, c[1] + ux[1] * fu * l0 + uy[1] * fv * l1)
        elif at in (None, 'centroid') or isinstance(at, str):
            pid = X.get('part') if at in (None, 'centroid') else at
            poly = parts_poly.get(pid) if pid else next(iter(parts_poly.values()))
            if poly is None:
                raise SpecError(f'extras[{i}]: unknown part {pid!r}')
            at = (poly.centroid.x, poly.centroid.y)
        x, y = at
        z0 = z_of(X.get('z', 0), tops, x, y)
        if t in ('box', 'chimney'):
            w, d, h = X.get('size', [0.6, 0.6, 1.2])
            mesh.box(m, x, y, w, d, z0, z0 + h, angle=X.get('angle', 0))
        elif t == 'cylinder':
            mesh.cylinder(m, x, y, X.get('radius', 1.0), z0, z0 + X.get('height', 2.0), n=X.get('sides', 12))
        elif t == 'drum':
            r, h, n = X.get('radius', 3.0), X.get('height', 4.0), X.get('sides', 12)
            mesh.cylinder(m, x, y, r, z0, z0 + h, n=n, rot=math.pi / n)
            nw = X.get('windows', n // 2 if n >= 8 else 0)
            for k in range(nw):
                ang = 2 * math.pi * (k + 0.5) / nw if nw != n else 2 * math.pi * k / n
                # slit window on the facet facing ang
                fa = 2 * math.pi * round(ang / (2 * math.pi / n)) / n
                ap = (x + r * math.cos(fa) * math.cos(math.pi / n), y + r * math.sin(fa) * math.cos(math.pi / n))
                tvec = (-math.sin(fa), math.cos(fa))
                wv = 0.3
                p0 = (ap[0] - tvec[0] * wv, ap[1] - tvec[1] * wv)
                p1 = (ap[0] + tvec[0] * wv, ap[1] + tvec[1] * wv)
                F = Face(mesh, p0, p1, (math.cos(fa), math.sin(fa)), z0=z0)
                hz = (0.0, 2 * wv, h * 0.3, h * 0.75 - wv, True)
                F.rect('glass', hz[0], hz[1], hz[2], hz[3] + wv, -0.02)
                fc.surround(F, hz, m='trim', w=0.12, proj=0.06)
            rt = X.get('roof', 'cone')
            rh = X.get('roof_height', r * (1.3 if rt == 'cone' else 1.0))
            rm = X.get('roof_color', 'roof')
            if rm.startswith('#'):
                colours[f'x{i}_roof'] = rm
                rm = f'x{i}_roof'
            if rt == 'cone':
                mesh.lathe(rm, x, y, z0 + h, z0 + h + rh, r * 1.08, [(0, 1.0), (1, 0.0)], n=n)
                mesh.fill(rm, Polygon([(x + r * 1.08 * math.cos(2 * math.pi * k / n), y + r * 1.08 * math.sin(2 * math.pi * k / n)) for k in range(n)]), z0 + h)
            else:
                roofs.lathe_roof(mesh, x, y, r, z0 + h, rh, rt, rm, n=max(n, 12))
            tops[X.get('id', f'extra{i}')] = z0 + h + rh
        elif t in ('spire', 'cone'):
            r, h = X.get('radius', 0.8), X.get('height', 6.0)
            mesh.lathe(m, x, y, z0, z0 + h, r, [(0, 1.0), (1, 0.0)], n=X.get('sides', 8))
        elif t in ('dome', 'onion'):
            r = X.get('radius', 2.0)
            roofs.lathe_roof(mesh, x, y, r, z0, X.get('height', r if t == 'dome' else 2.2 * r), t, m, n=X.get('sides', 16))
        elif t == 'pyramid':
            w = X.get('size', [2, 2, 2])
            mesh.lathe(m, x, y, z0, z0 + w[2], w[0] / math.sqrt(2), [(0, 1.0), (1, 0.0)], n=4)
        elif t == 'cross':
            s = X.get('size', 1.6)
            mesh.box(m, x, y, 0.12, 0.12, z0, z0 + s)
            mesh.box(m, x, y, s * 0.6, 0.12, z0 + s * 0.6, z0 + s * 0.72, angle=X.get('angle', 0))
        elif t == 'prism':
            poly = Polygon(X['ring'])
            mesh.prism(m, poly, z0, z0 + X.get('height', 1.0))
        else:
            raise SpecError(f'extras[{i}]: unknown type {t!r}')


def roof_groups(Ps, polys):
    """Touching parts with the same pitched roof type and the same eave height share one roof surface (no false
    hips along the seams). Returns {part id: union polygon} for parts in a group of two or more."""
    from shapely.ops import unary_union
    info = {}
    for P, _ in Ps:
        R = P.get('roof', {})
        if R.get('type') in ('hipped', 'pyramid', 'mansard') and R.get('join', True):
            info[P['id']] = (R['type'], round(P.get('base_height', 0.0) + levels(P)[-1], 2), R.get('pitch'))
    ids = list(info)
    parent = {i: i for i in ids}

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i in ids:
        for j in ids:
            if i < j and info[i] == info[j] and polys[i].buffer(0.3).intersects(polys[j]):
                parent[find(i)] = find(j)
    groups = {}
    for i in ids:
        groups.setdefault(find(i), []).append(i)
    out = {}
    for g in groups.values():
        if len(g) > 1:
            u = unary_union([polys[i].buffer(0.05, join_style='mitre') for i in g]).buffer(-0.05, join_style='mitre')
            if u.geom_type == 'Polygon':
                u = clean_polygon(u, 0.05)
                for i in g:
                    out[i] = u
    return out


# ======================================================================================================================
# main

def build(spec, spec_dir, lod=None):
    osm = load_osm(spec, spec_dir)
    ROOF_FN.clear()
    lod = fc.DETAIL[spec.get('detail', 'high')] if lod is None else lod
    grammar = spec.get('grammar', 'classic')
    colours = dict(BASE_COLOURS)
    colours.update({k: v for k, v in spec.get('colors', {}).items()})
    colours = derive_colours({k: v for k, v in colours.items()})
    mesh = Mesh()
    roads = []
    if osm:
        roads = [(LineString(r['line']), r.get('name') or r.get('highway')) for r in osm.get('roads', []) if len(r['line']) >= 2]
    neighbours = []
    if osm:
        for nb in osm.get('neighbours', []):
            if not blocks_walls(nb):
                continue
            try:
                neighbours.append((Polygon(nb['rings'][0]).buffer(0.25), float(nb['height']), 'nb'))
            except Exception:
                pass
    # resolve parts
    polys, Ps = {}, []
    for i, part in enumerate(spec['parts']):
        g = part.get('grammar', grammar)
        P = merge(PART[g], {k: v for k, v in part.items() if k not in ('facade', 'street', 'other', 'edges')})
        P.setdefault('id', f'part{i}')
        P['grammar'] = g
        if P['id'] in polys:
            raise SpecError(f'parts[{i}]: duplicate id {P["id"]!r}')
        geom = footprint(part, osm, polys)
        pieces = [g for g in (geom.geoms if hasattr(geom, 'geoms') else [geom]) if g.geom_type == 'Polygon' and g.area >= 1]
        pieces.sort(key=lambda g: -g.area)
        for k, g in enumerate(pieces):
            Pk = dict(P)
            if k:
                Pk['id'] = f'{P["id"]}_{k + 1}'   # a footprint cut in two becomes two parts with the same settings
            polys[Pk['id']] = clean_polygon(g, part.get('simplify', 0))
            Ps.append((Pk, part))
    own_mine = set()
    if osm:
        own_mine = {osm['target']['id']} | {p['id'] for p in osm.get('parts', [])}
    report = {'parts': [], 'lod': lod}
    joined = roof_groups(Ps, polys)
    tops = {}
    main_mesh = mesh
    for P, part in Ps:
        mesh = Mesh()
        poly = polys[P['id']]
        lev = levels(P)
        E = lev[-1]
        base = P.get('base_height', 0.0)
        tops[P['id']] = base + E
        blockers = [b for b in neighbours if not b[0].contains(poly.representative_point())]
        for Q, _ in Ps:
            if Q['id'] != P['id'] and Q.get('base_height', 0.0) < 0.5 + base:
                qtop = Q.get('base_height', 0.0) + levels(Q)[-1]
                if qtop > base + 0.5:
                    blockers.append((polys[Q['id']].buffer(0.2), qtop - base, 'own'))
        g = P['grammar']
        street_list = part.get('street_edges')
        signs = edge_ends(poly)
        eds = edges(poly)
        pr = {'id': P['id'], 'floors': P['floors'], 'wall_height': round(E, 2), 'base': base, 'edges': []}
        street_flags, bays_by_edge = {}, {}
        for ei, (a, b, n) in enumerate(eds):
            F = Face(mesh, a, b, n, z0=base)
            L = F.L
            road = street_edge(a, b, n, roads) if street_list is None else None
            is_street = (ei in street_list) if street_list is not None else road is not None
            street_flags[ei] = is_street
            C = merge(FACADE[g], {} if is_street else OTHER_SIDE.get(g, {}))
            C = merge(C, part.get('facade'))
            C = merge(C, part.get('street') if is_street else part.get('other'))
            C = merge(C, (part.get('edges') or {}).get(str(ei)))
            runs = runs_on(a, b, n, blockers) if L > 0.3 else []
            ext = signs[ei]
            ops, bays = dress_wall(mesh, F, C, P, lev, runs, ext, {'street': is_street}, lod)
            bays_by_edge[ei] = bays
            facing, deg = compass(n)
            party = sum(r[1] - r[0] for r in runs if r[3] == 'nb') / max(L, 1e-6)
            pr['edges'].append({'i': ei, 'len': round(L, 1), 'faces': facing, 'normal': [round(n[0], 3), round(n[1], 3)], 'street': is_street,
                                'road': road if isinstance(road, str) else None, 'party': round(party, 2),
                                'bays': len(bays), 'kind': C['kind']})
        if base > 0.05:
            mesh.fill('wall', poly, base)
        build_roof(mesh, poly, P, base, E, street_flags, bays_by_edge, lod, joined.get(P['id']))
        pr['top'] = round(max(max(t[0][2], t[1][2], t[2][2]) for v in mesh.tris.values() for t in v), 2)
        report['parts'].append(pr)
        own = part.get('colors') or {}
        if own:
            local = derive_colours({**colours, **own})
            changed = {m for m in mesh.tris if local.get(m) != colours.get(m)}
        else:
            changed = set()
        for m, v in mesh.tris.items():
            name = f'{m}_{P["id"]}' if m in changed else m
            if m in changed:
                colours[name] = local[m]
            main_mesh.tris.setdefault(name, []).extend(v)
    mesh = main_mesh
    build_extras(mesh, spec.get('extras'), polys, tops, colours)
    used = {m: colours[m] for m in mesh.tris}
    missing = [m for m, c in used.items() if not c]
    if missing:
        raise SpecError(f'no colour for materials {missing}')
    report['triangles'] = mesh.count()
    report['materials'] = {m: len(v) for m, v in sorted(mesh.tris.items(), key=lambda kv: -len(kv[1]))}
    return mesh, used, report, polys
