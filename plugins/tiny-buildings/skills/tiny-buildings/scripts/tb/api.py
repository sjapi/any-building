"""The tiny-buildings primitives API: what a per-building generator (build_<slug>.py) composes.

    from tb.api import *
    m = Model(__file__, 'Charents St 4', city='Yerevan', colors={'wall': '#8f6c63', 'roof': '#c3c8bb'})
    main = m.part(m.footprint('osm'), floors=5, ground_floor_height=4.0, floor_height=3.2, roof={'type': 'hipped'})
    m.build_parts()                       # walls, openings, cornices, roofs of every part (needs all parts known)
    F = m.wall_of(main, 2)                # a wall plane of the part for bespoke additions
    arch_row(F, 2.0, 14.0, 0.0, 3.6, count=4)
    m.save()                              # GLB + checks + renders + viewer + credits

Everything is in local metres: x east, y north, z up, origin at the OSM footprint centroid. Colours are roles
(material names) mapped to '#rrggbb' in m.colors. See references/primitives-api.md for every function.
"""
import json
import math
import os
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

from . import builder as B
from . import facade as fc
from . import roofs as rf
from .geo import clean_polygon, compass, edge_ends, edges as _edges, mrr_axes, ngon, rect_polygon, street_edge
from .mesh import Face, Mesh
from .presets import BASE_COLOURS, FACADE, PART, derive_colours, merge

SKILL = Path(__file__).resolve().parents[2]

__all__ = ['Model', 'Face', 'rect', 'ring', 'circle', 'fit_circle', 'halfplane', 'inset', 'clip', 'subtract', 'palette', 'roof_profile', 'bays', 'pick',
           'window', 'window_grid', 'arch_row', 'portal', 'door', 'shop', 'balcony', 'cornice', 'band',
           'curtain_wall', 'rustication', 'wall_with_holes', 'colonnade', 'column', 'reveal', 'glazing', 'surround',
           'math', 'np', 'Polygon', 'Point']


# ======================================================================================================================
# footprints

def rect(cx, cy, w, d, angle=0.0):
    """Rectangle centred at (cx, cy), w along the angle (deg ccw from east), d across."""
    return rect_polygon(cx, cy, w, d, angle)


def ring(points):
    """Polygon from [(x, y), ...] in local metres (any orientation)."""
    return clean_polygon(Polygon(points), 0)


def circle(cx, cy, r, sides=24, rotate=0.0):
    return ngon(cx, cy, r, sides, rotate)


def fit_circle(points):
    """Least-squares circle through [(x, y), ...] (e.g. the vertices of a curved OSM wall): ((cx, cy), r)."""
    P = np.asarray(points, float)
    A = np.c_[2 * P, np.ones(len(P))]
    b = (P ** 2).sum(1)
    (cx, cy, k), *_ = np.linalg.lstsq(A, b, rcond=None)
    return (float(cx), float(cy)), float(math.sqrt(k + cx * cx + cy * cy))


def halfplane(a, b, size=500.0):
    """The half of the plane to the left of the directed line a -> b (to cut circles and footprints)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L * size, dy / L * size
    nx, ny = -uy, ux
    return Polygon([(a[0] - ux, a[1] - uy), (a[0] + ux, a[1] + uy), (a[0] + ux + nx, a[1] + uy + ny),
                    (a[0] - ux + nx, a[1] - uy + ny)])


def inset(poly, d):
    """Shrink (d > 0) or grow (d < 0) a footprint with mitred corners."""
    return clean_polygon(poly.buffer(-d, join_style='mitre'), 0)


def _anchor(new, ref):
    """Rotate new's outer ring to start at ref's first vertex (when it survived the cut), so the edge numbers of
    the untouched walls stay the same as in the OSM footprint."""
    if new.geom_type != 'Polygon':
        return new
    p0 = ref.exterior.coords[0]
    pts = list(new.exterior.coords)[:-1]
    k = min(range(len(pts)), key=lambda i: math.dist(pts[i], p0))
    if math.dist(pts[k], p0) > 0.3:
        return new
    pts = pts[k:] + pts[:k]
    return Polygon(pts, [list(r.coords) for r in new.interiors])


def clip(poly, other):
    """The part of poly inside other (edge numbers kept where possible)."""
    return _anchor(clean_polygon(poly.intersection(other), 0), poly)


def subtract(poly, *others):
    """poly minus the other shapes; a shape fully inside becomes a courtyard (its walls come after the outer
    walls in the edge numbering). Edge numbers of the untouched outer walls are kept."""
    out = poly
    for o in others:
        out = out.difference(o)
    if out.geom_type == 'MultiPolygon':
        return out
    return _anchor(clean_polygon(out, 0), poly)


def roof_profile(kind='hipped', pitch=22.0, height=3.2, lower_pitch=65.0, upper_pitch=15.0, cap=None):
    """g(d): how far a roof rises at a distance d (m) in from its eave line. 'hipped' | 'mansard'."""
    g, _ = rf.profile(kind, pitch, cap=cap, mansard={'height': height, 'lower_pitch': lower_pitch,
                                                     'upper_pitch': upper_pitch})
    return g


def palette(name):
    """A named starting colour from assets/palette.json ('paris limestone', 'zinc (Paris)', ...)."""
    pal = json.loads((SKILL / 'assets' / 'palette.json').read_text())
    for group in pal.values():
        if isinstance(group, dict) and name in group:
            return group[name]
    raise KeyError(f'{name!r} is not in assets/palette.json')


# ======================================================================================================================
# facade primitives (thin, documented wrappers; F is a Face)

bays = fc.bays_in
pick = fc.pick
reveal, glazing, surround, rustication = fc.reveal, fc.glazing, fc.surround, fc.rustication


def wall_with_holes(F, s0, s1, z0, z1, holes, role='wall'):
    """Wall rectangle with openings cut out. holes: [(s0, s1, z0, z_spring, arched)]."""
    fc.wall_holes(F, role, s0, s1, z0, z1, holes)


def window(F, s, z_sill, w=1.3, h=1.9, arched=False, surrounds=False, hoods=False, sill=True, depth=0.22,
           mullion=True, transom=True, lod=2):
    """One window centred at s: reveal, glass, frame, mullion, transom, sill, optional architrave. Returns the hole
    (cut it out of the wall with wall_with_holes)."""
    zs = z_sill + h - (w / 2 if arched else 0)
    hole = (s - w / 2, s + w / 2, z_sill, zs, arched)
    fc.window(F, hole, {'surrounds': surrounds, 'hoods': hoods, 'sills': sill, 'mullion': mullion,
                        'transom': transom, 'reveal_depth': depth}, lod, front=True)
    return hole


def window_grid(F, s0, s1, levels, w=1.3, h=1.9, sill=0.9, pitch=3.3, count=None, floors=None, arched=False,
                surrounds=False, hoods=False, role='wall', skip=None, holes=(), lod=2):
    """A regular grid of windows on a wall span s0..s1 for the floors whose bottoms are `levels` (the last value is
    the wall top), and the wall around them. skip(floor, bay) -> True leaves a cell solid (or for your own opening:
    pass its hole in `holes` so the wall is cut for it too). Returns the bay centres."""
    cs = fc.bays_in(s0, s1, pitch, count)
    hs = list(holes)
    for j, z in enumerate(levels[:-1]):
        if floors is not None and j not in floors:
            continue
        for k, c in enumerate(cs):
            if skip and skip(j, k):
                continue
            hs.append(window(F, c, z + sill, w, min(h, levels[j + 1] - z - sill - 0.3), arched, surrounds, hoods,
                             lod=lod))
    fc.wall_holes(F, role, s0, s1, levels[0], levels[-1], hs)
    return cs


def arch_row(F, s0, s1, z0, height, count=None, pitch=3.5, pier=0.8, depth=1.6, back='shop_glass', role='wall',
             archivolt=True, lod=2):
    """An arcade: round arches of equal width on piers, `depth` deep, with the wall around them from z0 to
    z0 + height. back: the role of the panel at the back ('shop_glass', 'reveal_dark' for a dark passage, None to
    leave it open). Returns the holes."""
    cs = fc.bays_in(s0, s1, pitch, count)
    if not cs:
        return []
    p = (s1 - s0) / len(cs) if count else pitch
    w = p - pier
    holes = [(c - w / 2, c + w / 2, z0, z0 + height - w / 2 - 0.25, True) for c in cs]
    fc.wall_holes(F, role, s0, s1, z0, z0 + height, holes)
    for h in holes:
        fc.reveal(F, h, depth)
        if back:
            F.rect(back, h[0], h[1], h[2], fc.top_of(h), depth)   # its arch corners hide behind the wall
        if archivolt:
            fc.surround(F, h, w=0.2, proj=0.06, key=lod >= 2)
    return holes


def portal(F, s, w=1.6, h=2.8, z=0.15, lod=2):
    """A street door with a stone architrave and a cornice hood. Returns the hole."""
    hole = (s - w / 2, s + w / 2, z, z + h, False)
    fc.door(F, hole, lod, portal=True)
    return hole


def door(F, s, w=1.3, h=2.4, z=0.15, canopy=False, arched=False, lod=2):
    hole = (s - w / 2, s + w / 2, z, z + h - (w / 2 if arched else 0), arched)
    fc.door(F, hole, lod, canopy=canopy)
    return hole


def shop(F, s, w=2.6, z=0.45, h=3.2, arched=False, awning=False, lod=2):
    hole = (s - w / 2, s + w / 2, z, z + h - (w / 2 if arched else 0), arched)
    fc.shop(F, hole, lod, awning=awning)
    return hole


def balcony(F, style, s0, s1, z, depth=None, lod=2):
    """A balcony on the face at floor height z, from s0 to s1: 'iron' | 'stone' | 'soviet' | 'soviet_glazed' |
    'glass' | 'juliet'."""
    if style == 'iron':
        fc.iron_balcony(F, s0, s1, z, lod, dep=depth or 0.9)
    elif style == 'stone':
        fc.stone_balcony(F, s0, s1, z, lod, dep=depth or 0.95)
    elif style in ('soviet', 'soviet_glazed'):
        fc.soviet_balcony(F, s0, s1, z, lod, dep=depth or 1.1, glazed=style == 'soviet_glazed')
    elif style == 'glass':
        fc.glass_balcony(F, s0, s1, z, lod, dep=depth or 1.3)
    elif style == 'juliet':
        fc.juliet(F, s0, s1, z, lod)
    else:
        raise ValueError(f'balcony style {style!r}')


def cornice(F, s0, s1, z_top, depth=1.0, kind='classic', ends=(0, 0), lod=2, modillion_pitch=None):
    """A crown moulding whose top is at z_top. kind 'classic' (frieze, modillions, corona) or 'simple'.
    ends: +1 at a convex corner (extend), -1 reflex, 0 mid-wall - see Model.corners(). A larger modillion_pitch
    (default 0.62 m) saves triangles on long cornices."""
    if kind == 'classic':
        fc.cornice_classic(F, s0, s1, z_top, depth, ends, lod, modillion_pitch=modillion_pitch)
    else:
        fc.cornice_simple(F, s0, s1, z_top, depth, ends)


def band(F, s0, s1, z, height=0.2, proj=0.12, ends=(0, 0), role='trim'):
    fc.band(F, s0, s1, z - height, z, proj, ends, role)


def curtain_wall(F, s0, s1, levels, spandrel=0.9, mullion_pitch=1.5, fin=0.12, role='spandrel'):
    """Glass curtain wall over the floors in `levels`: spandrel bands, recessed glass, vertical mullion fins."""
    strips = [(s0 + 0.1, s1 - 0.1, z0 + spandrel, z1, False) for z0, z1 in zip(levels, levels[1:])]
    fc.wall_holes(F, role, s0, s1, levels[0], levels[-1], strips)
    for h in strips:
        F.rect('glass', h[0], h[1], h[2], h[3], 0.1)
        F.q('reveal', (h[0], h[2], 0), (h[0], h[2], 0.1), (h[0], h[3], 0.1), (h[0], h[3], 0))
        F.q('reveal', (h[1], h[2], 0), (h[1], h[3], 0), (h[1], h[3], 0.1), (h[1], h[2], 0.1))
    for c in fc.bays_in(s0, s1, mullion_pitch):
        s = c - mullion_pitch / 2
        if s0 + 0.2 < s < s1 - 0.2:
            F.slab('mullion', s - 0.035, s + 0.035, levels[0], levels[-1], 0.1 + fin, d0=0.1)


def column(F, s, z0, z1, d=-0.6, r=0.25, role='trim', sides=10):
    """A free-standing round column in front of the face (d < 0 is in front), base and capital included."""
    x, y = F.at(s, d)
    m = F.mesh
    zb, zt = z0 + F.z0, z1 + F.z0
    m.box(role, x, y, r * 2.6, r * 2.6, zb, zb + 0.25)
    m.lathe(role, x, y, zb + 0.25, zt - 0.4, r, [(0, 1.1), (0.05, 1.0), (0.85, 0.9), (1.0, 0.9)], n=sides)
    m.lathe(role, x, y, zt - 0.4, zt - 0.12, r, [(0, 0.95), (0.5, 1.1), (1.0, 1.5)], n=sides)
    m.box(role, x, y, r * 3.4, r * 3.4, zt - 0.12, zt)


def colonnade(F, s0, s1, z0, z1, count, d=-1.5, r=0.3, entablature=0.9, role='trim'):
    """A row of columns in front of the face carrying an entablature slab back to the wall (a portico)."""
    for k in range(count):
        s = s0 + (s1 - s0) * k / max(1, count - 1)
        column(F, s, z0, z1, d, r, role)
    F.slab(role, s0 - r * 1.8, s1 + r * 1.8, z1, z1 + entablature, -d + r * 1.8, top=True, bottom=True)


# ======================================================================================================================
# the model

class Model:
    """One building. `here` is the generator's __file__ (or its folder): outputs go next to it, osm.json is read
    from there."""

    def __init__(self, here, name, osm='osm.json', colors=None, grammar='classic', city=None, evidence=None,
                 limits=None, camera=None, max_triangles=25000, detail='high'):
        here = Path(here).resolve()
        self.dir = here.parent if here.is_file() or here.suffix == '.py' else here
        self.name, self.city, self.grammar = name, city, grammar
        self.evidence, self.limits, self.camera = list(evidence or []), limits, camera or {}
        self.max_triangles = max_triangles
        env = os.environ.get('TB_LOD')
        self.lod = int(env) if env is not None else fc.DETAIL[detail]
        p = self.dir / osm if osm else None
        self.osm = json.loads(p.read_text()) if p and p.exists() else None
        if osm and self.osm is None and osm != 'osm.json':
            raise B.SpecError(f'{p} not found (run fetch_osm.py --dir {self.dir.name})')
        c = dict(BASE_COLOURS)
        c.update(colors or {})
        self.colors = c
        self.mesh = Mesh()
        self._parts = []                # (P, part-config) queued until build_parts()
        self.polys = {}
        self.info = {}
        self.report = {'parts': [], 'lod': self.lod}
        self._built = False
        self.tops = {}
        B.ROOF_FN.clear()
        self.roads, self.neighbours = [], []
        if self.osm:
            self.roads = [(LineString(r['line']), r.get('name') or r.get('highway')) for r in self.osm.get('roads', [])
                          if len(r['line']) >= 2]
            for nb in self.osm.get('neighbours', []):
                if B.blocks_walls(nb):
                    try:
                        self.neighbours.append((Polygon(nb['rings'][0]).buffer(0.25), float(nb['height']), 'nb'))
                    except Exception:
                        pass

    # -- colours --------------------------------------------------------------------------------------------------
    def color(self, role, hex_colour):
        """Add or change a colour role; returns the role name (use it as a material)."""
        self.colors[role] = hex_colour
        return role

    # -- footprints -----------------------------------------------------------------------------------------------
    def footprint(self, ref='osm', simplify=0.0):
        """'osm' (the fetched target), 'osm:way/ID' (a building part or neighbour in osm.json)."""
        return clean_polygon(B.osm_ring(self.osm, ref[4:] if ref.startswith('osm:') else ref), simplify)

    def edges(self, poly):
        """[{'i', 'a', 'b', 'n', 'len', 'faces', 'street'}] for a footprint (counter-clockwise, outward normals)."""
        out = []
        for i, (a, b, n) in enumerate(_edges(poly)):
            road = street_edge(a, b, n, self.roads)
            out.append({'i': i, 'a': a, 'b': b, 'n': n, 'len': math.hypot(b[0] - a[0], b[1] - a[1]),
                        'faces': compass(n)[0], 'street': road})
        return out

    def wall(self, a, b, n, z0=0.0):
        """A Face (wall plane) from a to b with outward normal n, its ground at z0."""
        return Face(self.mesh, a, b, n, z0=z0)

    def wall_of(self, part_id, edge_index):
        """The Face of one edge of a built part (for bespoke additions on top of the generated facade)."""
        poly = self.polys[part_id]
        a, b, n = _edges(poly)[edge_index]
        return Face(self.mesh, a, b, n, z0=self.info[part_id]['base'])

    # -- solids ---------------------------------------------------------------------------------------------------
    def prism(self, role, poly, z0, z1, top=None):
        self.mesh.prism(role, poly, z0, z1, top=top)

    def box(self, role, cx, cy, w, d, z0, z1, angle=0.0, top=None):
        self.mesh.box(role, cx, cy, w, d, z0, z1, angle=angle, top=top)

    def cylinder(self, role, cx, cy, r, z0, z1, sides=12):
        self.mesh.cylinder(role, cx, cy, r, z0, z1, n=sides)

    def lathe(self, role, cx, cy, z0, z1, r, profile, sides=12):
        """Solid of revolution; profile [(f 0..1 along z, radius factor)]."""
        self.mesh.lathe(role, cx, cy, z0, z1, r, profile, n=sides)

    def fill(self, role, poly, z):
        self.mesh.fill(role, poly, z)

    def quad(self, role, a, b, c, d):
        self.mesh.quad(role, a, b, c, d)

    def tri(self, role, a, b, c):
        self.mesh.tri(role, a, b, c)

    def terraces(self, poly, z0, steps, role='wall', top='roof_flat', parapet=0.0):
        """Stepped volumes on top of `poly` at z0: steps = [(inset_m, height_m), ...] from the bottom up (insets
        measured from poly). Fills the ledges. Returns the top height."""
        z = z0
        self.mesh.fill(top, poly, z0)
        for d, h in steps:
            p = inset(poly, d) if d else poly
            self.mesh.prism(role, p, z, z + h, top=top)
            if parapet:
                rf.parapet(self.mesh, p, z + h, parapet, 'parapet', m_top='roof_trim')
            z += h
        return z

    # -- roofs ----------------------------------------------------------------------------------------------------
    def roof_flat(self, poly, z, parapet=0.0, parapet_w=0.25):
        self.mesh.fill('roof_flat', poly, z)
        if parapet:
            rf.parapet(self.mesh, poly, z, parapet, 'parapet', w=parapet_w, m_top='roof_trim')

    def _firewall_poly(self, poly, firewalls):
        """The footprint pushed out across the firewall edges, so the roof does not slope down to them. Tries
        shorter pushes until the straight-skeleton approximation covers the shape cleanly."""
        if not firewalls:
            return poly, None
        clp = poly.buffer(0.01, join_style='mitre')
        for reach in (14.0, 10.0, 7.0, 5.0, 3.5):
            ext = poly
            for k, (a, b, n) in enumerate(_edges(poly)):
                if k in firewalls:
                    ext = ext.union(Polygon([a, b, (b[0] + n[0] * reach, b[1] + n[1] * reach),
                                             (a[0] + n[0] * reach, a[1] + n[1] * reach)]))
            ext = clean_polygon(ext.buffer(0.01, join_style='mitre').buffer(-0.01, join_style='mitre'), 0.02)
            try:
                cover = sum(r.area for _, _, r in rf.skeleton_regions(orient(ext, 1.0)))
                if abs(cover - ext.area) <= 0.01 * ext.area:
                    return ext, clp
            except Exception:
                pass
        return ext, clp

    def roof_hipped(self, poly, z, pitch=22.0, overhang=0.0, ridge_height=None, kind='hipped', role='roof',
                    fascia=True, firewalls=None):
        """Hipped (or 'pyramid') roof over any footprint (L, U, courtyards) from wall top z, with an optional
        overhang and fascia. firewalls: edge indices where the roof does not slope (party walls between terraced
        buildings): the wall rises to meet the roof there. Returns z(x, y) of the roof surface."""
        if firewalls:
            src, clp = self._firewall_poly(poly, firewalls)
            g, bps = rf.profile(kind, pitch, cap=ridge_height)
            zf = rf.distance_roof(self.mesh, src, z, g, bps, role, clip=clp)
            rf.gable_walls(self.mesh, poly, z, zf, 'wall')
            return zf
        rp = poly.buffer(overhang, join_style='mitre') if overhang else poly
        g, bps = rf.profile(kind, pitch, cap=ridge_height)
        z0 = z - math.tan(math.radians(pitch)) * overhang
        zf = rf.distance_roof(self.mesh, rp, z0, g, bps, role)
        if overhang and fascia:
            rf.eave_trim(self.mesh, rp, z0, 'fascia')
            self.mesh.fill('fascia', rp.difference(poly), z0 - 0.18)
        return zf

    def roof_mansard(self, poly, z, height=3.2, lower_pitch=65.0, upper_pitch=15.0, role='roof', firewalls=None):
        """Mansard: steep lower slope `height` high, then a shallow top. firewalls as in roof_hipped.
        Returns z(x, y)."""
        g, bps = rf.profile('mansard', 0, mansard={'height': height, 'lower_pitch': lower_pitch,
                                                  'upper_pitch': upper_pitch})
        self.mesh.fill('roof_flat', poly, z)
        src, clp = self._firewall_poly(poly, firewalls)
        zf = rf.distance_roof(self.mesh, src, z, g, bps, role, clip=clp)
        if firewalls:
            rf.gable_walls(self.mesh, poly, z, zf, 'wall')
        return zf

    def roof_gable(self, poly, z, pitch=35.0, ridge='long', role='roof', gable_role='wall'):
        """Gable roof over the footprint's minimum rectangle axis; the gable ends are closed in gable_role."""
        zf = rf.gable_roof(self.mesh, poly, z, pitch, role, axis=ridge)
        rf.gable_walls(self.mesh, poly, z, zf, gable_role)
        return zf

    def dormer(self, a, b, n, s, z, roof_g, w=1.1, h=1.5, style='gable'):
        """A dormer on the roof slope above the wall a-b (outward normal n), s metres along it; z is the eave height
        and roof_g the roof profile (rise over distance in from the wall): roof_profile('mansard', ...) etc.
        style: 'gable' | 'arch' | 'flat'."""
        B.dormer_at(self.mesh, a, b, n, s, z, roof_g, w, h, style, self.lod)

    def dome(self, cx, cy, r, z, height=None, kind='dome', role='roof', sides=16):
        """'dome' | 'onion' | 'cone' standing on z."""
        h = height or {'dome': r, 'onion': 2.2 * r, 'cone': 1.4 * r}[kind]
        rf.lathe_roof(self.mesh, cx, cy, r, z, h, kind, role, n=sides)
        return z + h

    def drum(self, cx, cy, r, z, height, sides=12, windows=6, roof='cone', roof_height=None, role='wall',
             roof_role='roof'):
        """A polygonal drum with arched slit windows and a cone / dome / onion on top. Returns the top height."""
        spec = {'type': 'drum', 'at': [cx, cy], 'z': z, 'radius': r, 'height': height, 'sides': sides,
                'windows': windows, 'roof': roof, 'color': role, 'roof_color': roof_role}
        if roof_height:
            spec['roof_height'] = roof_height
        tops = {}
        B.build_extras(self.mesh, [spec], {'_': Point(cx, cy).buffer(r)}, tops, self.colors)
        return tops['extra0']

    # -- preset parts ---------------------------------------------------------------------------------------------
    def part(self, footprint, id=None, **cfg):
        """Queue a volume dressed by the presets (the spec.json part keys: floors, ground_floor_height,
        floor_height, floor_heights, grammar, facade, street, other, edges, street_edges, party_walls, cornice,
        roof, base_height, colors). footprint: a Polygon or 'osm' / 'osm:way/ID'. Returns the part id."""
        if isinstance(footprint, str):
            footprint = self.footprint(footprint)
        pid = id or f'part{len(self._parts)}'
        g = cfg.get('grammar', self.grammar)
        P = merge(PART[g], {k: v for k, v in cfg.items() if k not in ('facade', 'street', 'other', 'edges')})
        P['id'], P['grammar'] = pid, g
        pieces = [footprint] if footprint.geom_type == 'Polygon' else sorted(footprint.geoms, key=lambda q: -q.area)
        for k, poly in enumerate(pieces):
            Pk = dict(P)
            if k:
                Pk['id'] = f'{pid}_{k + 1}'
            if Pk['id'] in self.polys:
                raise B.SpecError(f'duplicate part id {Pk["id"]!r}')
            self.polys[Pk['id']] = orient(poly, 1.0)
            self._parts.append((Pk, cfg))
        return pid

    def build_parts(self):
        """Build every queued part: facades on every edge (street / other / party walls), cornices, roofs (touching
        parts with equal roofs share one surface). Returns {part id: info} with eaves, top, base, edges."""
        if self._built:
            return self.info
        self._built = True
        colours = derive_colours(dict(self.colors))
        joined = B.roof_groups(self._parts, self.polys)
        lod = self.lod
        for P, part in self._parts:
            mesh = Mesh()
            poly = self.polys[P['id']]
            lev = B.levels(P)
            E = lev[-1]
            base = P.get('base_height', 0.0)
            self.tops[P['id']] = base + E
            blockers = [b for b in self.neighbours if not b[0].contains(poly.representative_point())]
            for Q, _ in self._parts:
                if Q['id'] != P['id'] and Q.get('base_height', 0.0) < 0.5 + base:
                    qtop = Q.get('base_height', 0.0) + B.levels(Q)[-1]
                    if qtop > base + 0.5:
                        blockers.append((self.polys[Q['id']].buffer(0.2), qtop - base, 'own'))
            g = P['grammar']
            street_list = part.get('street_edges')
            signs = edge_ends(poly)
            pr = {'id': P['id'], 'floors': P['floors'], 'wall_height': round(E, 2), 'base': base, 'edges': []}
            street_flags, bays_by_edge = {}, {}
            for ei, (a, b, n) in enumerate(_edges(poly)):
                F = Face(mesh, a, b, n, z0=base)
                road = street_edge(a, b, n, self.roads) if street_list is None else None
                is_street = (ei in street_list) if street_list is not None else road is not None
                street_flags[ei] = is_street
                C = merge(FACADE[g], {} if is_street else B.OTHER_SIDE.get(g, {}))
                C = merge(C, part.get('facade'))
                C = merge(C, part.get('street') if is_street else part.get('other'))
                C = merge(C, (part.get('edges') or {}).get(str(ei)))
                runs = B.runs_on(a, b, n, blockers) if F.L > 0.3 else []
                ext = signs[ei]
                ops, bays_ = B.dress_wall(mesh, F, C, P, lev, runs, ext, {'street': is_street}, lod)
                bays_by_edge[ei] = bays_
                party = sum(r[1] - r[0] for r in runs if r[3] == 'nb') / max(F.L, 1e-6)
                pr['edges'].append({'i': ei, 'len': round(F.L, 1), 'faces': compass(n)[0],
                                    'normal': [round(n[0], 3), round(n[1], 3)], 'street': is_street,
                                    'road': road if isinstance(road, str) else None, 'party': round(party, 2),
                                    'bays': len(bays_), 'kind': C['kind']})
            if base > 0.05:
                mesh.fill('wall', poly, base)
            B.build_roof(mesh, poly, P, base, E, street_flags, bays_by_edge, lod, joined.get(P['id']))
            pr['top'] = round(max(max(t[0][2], t[1][2], t[2][2]) for v in mesh.tris.values() for t in v), 2)
            self.report['parts'].append(pr)
            self.info[P['id']] = {'eaves': base + E, 'top': pr['top'], 'base': base, 'levels': [base + z for z in lev],
                                  'edges': pr['edges'], 'bays': bays_by_edge}
            own = part.get('colors') or {}
            changed = set()
            if own:
                local = derive_colours({**colours, **own})
                changed = {mm for mm in mesh.tris if local.get(mm) != colours.get(mm)}
            for mm, v in mesh.tris.items():
                name = f'{mm}_{P["id"]}' if mm in changed else mm
                if mm in changed:
                    self.colors[name] = local[mm]
                self.mesh.tris.setdefault(name, []).extend(v)
        return self.info

    def roof_z(self, part_id, x, y):
        """Height of a built part's roof surface at (x, y)."""
        return B.ROOF_FN[part_id](x, y)

    def extras(self, items):
        """spec.json-style extras (drum, dome, spire, chimney, box, cross...) - see spec-format.md."""
        self.build_parts()
        B.build_extras(self.mesh, items, self.polys, self.tops, self.colors)

    def at_frac(self, part, u, v):
        """Point at fractions of a footprint's minimum rectangle (a Polygon or a part id): u along the long side,
        v across, both -0.5..0.5 ([0, 0] = centre)."""
        poly = self.polys[part] if isinstance(part, str) else part
        ux, uy, c, l0, l1 = mrr_axes(poly)
        return (c[0] + ux[0] * u * l0 + uy[0] * v * l1, c[1] + ux[1] * u * l0 + uy[1] * v * l1)

    def corners(self, poly):
        """Per edge (same order as m.edges): (start, end) corner signs, +1 convex / -1 reflex - pass them as `ends`
        to cornice() and band() so the mouldings mitre around the building."""
        return edge_ends(poly)

    # -- output ---------------------------------------------------------------------------------------------------
    def finish(self):
        """(mesh, used colours, report, polys) - the build without writing files."""
        self.build_parts()
        if not self.report['parts'] and self.osm:      # bespoke model: describe the OSM outline for plan and camera
            poly = self.footprint('osm')
            self.polys.setdefault('osm', poly)
            self.report['parts'].append({'id': 'osm', 'floors': None, 'wall_height': None, 'base': 0, 'edges': [
                {'i': e['i'], 'len': round(e['len'], 1), 'faces': e['faces'],
                 'normal': [round(e['n'][0], 3), round(e['n'][1], 3)], 'street': bool(e['street']),
                 'road': e['street'] if isinstance(e['street'], str) else None, 'party': 0.0, 'bays': 0,
                 'kind': 'custom'} for e in self.edges(poly)]})
        colours = derive_colours(dict(self.colors))
        used = {}
        for mm in self.mesh.tris:
            c = colours.get(mm) or self.colors.get(mm)
            if not c:
                raise B.SpecError(f'no colour for material {mm!r}: add it with m.color({mm!r}, "#rrggbb")')
            used[mm] = c
        self.report['triangles'] = self.mesh.count()
        self.report['materials'] = {k: len(v) for k, v in sorted(self.mesh.tris.items(), key=lambda kv: -len(kv[1]))}
        return self.mesh, used, self.report, self.polys

    def spec_like(self):
        return {'name': self.name, 'city': self.city, 'grammar': self.grammar, 'evidence': self.evidence,
                'limits': self.limits, 'camera': self.camera, 'max_triangles': self.max_triangles,
                'osm': 'osm.json' if self.osm else None}

    def save(self, views=None, embed=None, render=None):
        """Write model.glb, run the checks, render previews, write viewer.html, credits.json, build_report.json.
        Over max_triangles at a detail level that can still go lower, it exits with code 3 and run_generator.py
        reruns the generator with less detail (m.lod is 2 / 1 / 0: use it to thin out bespoke details too)."""
        from .pipeline import write_outputs
        mesh, used, report, polys = self.finish()
        if report['triangles'] > self.max_triangles and self.lod > 0 and os.environ.get('TB_RUNNER'):
            print(f'OVER BUDGET: {report["triangles"]} triangles > {self.max_triangles} at detail {self.lod}')
            raise SystemExit(3)                  # run_generator.py reruns the generator with less detail
        env_views = os.environ.get('TB_VIEWS')
        ok = write_outputs(self.dir, self.spec_like(), self.osm, mesh, used, report, polys,
                             views=views if views is not None else (env_views.split(',') if env_views is not None else None),
                             embed=embed if embed is not None else os.environ.get('TB_EMBED', '1') == '1',
                             render=render if render is not None else os.environ.get('TB_RENDER', '1') == '1')
        if not ok:
            raise SystemExit(1)
        return ok
