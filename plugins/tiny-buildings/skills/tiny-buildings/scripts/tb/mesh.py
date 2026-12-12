"""Triangle soup grouped by material, wall-plane helper, polygon fills and the GLB writer.

Every triangle belongs to a named material; each material is one flat colour (no textures, roughness 1, metal 0,
double sided). Positions are written non-indexed and without normals, so viewers shade every face flat.
"""
import json
import math
import struct

import numpy as np
import shapely
from shapely.geometry import MultiPolygon, Polygon


class Mesh:
    def __init__(self):
        self.tris = {}

    # -- raw ------------------------------------------------------------------------------------------------------
    def tri(self, m, a, b, c):
        a, b, c = np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)
        if np.linalg.norm(np.cross(b - a, c - a)) > 2e-5:
            self.tris.setdefault(m, []).append((a, b, c))

    def quad(self, m, a, b, c, d):
        self.tri(m, a, b, c)
        self.tri(m, a, c, d)

    def count(self):
        return sum(len(v) for v in self.tris.values())

    # -- solids ---------------------------------------------------------------------------------------------------
    def fill(self, m, poly, z):
        """Horizontal polygon (with holes) at height z."""
        for p in _polys(poly):
            if p.area < 1e-4:
                continue
            for t in shapely.constrained_delaunay_triangles(p).geoms:
                c = list(t.exterior.coords)[:3]
                self.tri(m, (c[0][0], c[0][1], z), (c[1][0], c[1][1], z), (c[2][0], c[2][1], z))

    def fill_fn(self, m, poly, zf):
        """Polygon draped on a height function zf(x, y) (planar pieces only)."""
        for p in _polys(poly):
            if p.area < 1e-4:
                continue
            for t in shapely.constrained_delaunay_triangles(p).geoms:
                c = list(t.exterior.coords)[:3]
                self.tri(m, *[(x, y, zf(x, y)) for x, y in c])

    def prism(self, m, poly, z0, z1, top=None, bottom=False, walls=True):
        """Extruded polygon: side walls, top (material `top` or m), optional bottom."""
        for p in _polys(poly):
            if walls:
                for ring in [p.exterior, *p.interiors]:
                    pts = list(ring.coords)
                    for a, b in zip(pts, pts[1:]):
                        self.quad(m, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1))
            if top is not False:
                self.fill(top or m, p, z1)
            if bottom:
                self.fill(m, p, z0)

    def box(self, m, cx, cy, w, d, z0, z1, angle=0.0, top=None):
        a = math.radians(angle)
        ux, uy = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        c = np.array([cx, cy])
        pts = [c + ux * sx * w / 2 + uy * sy * d / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.prism(m, Polygon(pts), z0, z1, top=top)

    def cylinder(self, m, cx, cy, r, z0, z1, n=12, top=None, rot=0.0):
        pts = [(cx + r * math.cos(rot + 2 * math.pi * k / n), cy + r * math.sin(rot + 2 * math.pi * k / n)) for k in range(n)]
        self.prism(m, Polygon(pts), z0, z1, top=top)

    def lathe(self, m, cx, cy, z0, z1, r, profile, n=8, cap=False):
        """Solid of revolution: profile [(f, k)] with f 0..1 along z0..z1 and k the radius factor."""
        rings = []
        for f, k in profile:
            z = z0 + (z1 - z0) * f
            rings.append([(cx + r * k * math.cos(2 * math.pi * i / n), cy + r * k * math.sin(2 * math.pi * i / n), z)
                          for i in range(n)])
        for r0, r1 in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                self.quad(m, r0[i], r0[j], r1[j], r1[i])
        if cap and profile[-1][1] > 1e-3:
            top = rings[-1]
            for i in range(1, n - 1):
                self.tri(m, top[0], top[i], top[i + 1])


def _polys(g):
    if g is None or g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, MultiPolygon):
        return list(g.geoms)
    return [x for x in getattr(g, 'geoms', []) if isinstance(x, Polygon)]


class Face:
    """A vertical wall plane along a->b (local metres) with outward normal n.
    Coordinates on the face: s along a->b from a, h height above the ground, d depth into the wall
    (d < 0 is in front of the wall surface)."""

    def __init__(self, mesh, a, b, n, z0=0.0):
        self.mesh = mesh
        self.z0 = z0
        self.a = np.array(a, float)
        b = np.array(b, float)
        self.L = float(np.linalg.norm(b - self.a))
        self.t = (b - self.a) / self.L
        self.n = np.array(n, float)

    def P(self, s, h, d=0.0):
        q = self.a + s * self.t - d * self.n
        return (q[0], q[1], h + self.z0)

    def rect(self, m, s0, s1, h0, h1, d=0.0):
        if s1 - s0 > 1e-4 and h1 - h0 > 1e-4:
            self.mesh.quad(m, self.P(s0, h0, d), self.P(s1, h0, d), self.P(s1, h1, d), self.P(s0, h1, d))

    def slab(self, m, s0, s1, h0, h1, proj, sides=(True, True), top=False, bottom=False, d0=0.0):
        """A box standing proud of the face: front at depth d0 - proj, back at d0."""
        if s1 - s0 < 1e-4 or h1 - h0 < 1e-4:
            return
        P, q = self.P, self.mesh.quad
        d = d0 - proj
        q(m, P(s0, h0, d), P(s1, h0, d), P(s1, h1, d), P(s0, h1, d))
        if sides[0]:
            q(m, P(s0, h0, d0), P(s0, h0, d), P(s0, h1, d), P(s0, h1, d0))
        if sides[1]:
            q(m, P(s1, h0, d), P(s1, h0, d0), P(s1, h1, d0), P(s1, h1, d))
        if top:
            q(m, P(s0, h1, d), P(s1, h1, d), P(s1, h1, d0), P(s0, h1, d0))
        if bottom:
            q(m, P(s0, h0, d0), P(s1, h0, d0), P(s1, h0, d), P(s0, h0, d))

    def q(self, m, *pts):
        self.mesh.quad(m, *[self.P(*p) for p in pts])

    def t3(self, m, *pts):
        self.mesh.tri(m, *[self.P(*p) for p in pts])

    def at(self, s, d):
        p = self.a + s * self.t - d * self.n
        return float(p[0]), float(p[1])


# ----------------------------------------------------------------------------------------------------------------------
# GLB

def srgb_to_linear(hex_colour):
    c = np.array([int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return [float(x) for x in np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)] + [1.0]


def write_glb(path, tris, colours, name='building', copyright_text=None, generator='tiny-buildings 0.1'):
    """tris: {material: [(a, b, c), ...]} in local ENU (x east, y north, z up); colours: {material: '#rrggbb'}.
    Writes one node per material under a named root; glTF axes are x = east, y = up, z = south."""
    blob = b''
    gltf = {'asset': {'version': '2.0', 'generator': generator}, 'scene': 0,
            'scenes': [{'name': name, 'nodes': [0]}], 'nodes': [{'name': name, 'children': []}],
            'meshes': [], 'materials': [], 'accessors': [], 'bufferViews': []}
    if copyright_text:
        gltf['asset']['copyright'] = copyright_text
    for m in sorted(tris):
        items = tris[m]
        if not items:
            continue
        data = np.array(items, dtype=np.float64).reshape(-1, 3)
        data = np.stack([data[:, 0], data[:, 2], -data[:, 1]], axis=1).astype(np.float32)
        raw = data.tobytes()
        gltf['bufferViews'].append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(raw), 'target': 34962})
        blob += raw
        gltf['accessors'].append({'bufferView': len(gltf['bufferViews']) - 1, 'componentType': 5126, 'count': len(data),
                                  'type': 'VEC3', 'min': data.min(0).tolist(), 'max': data.max(0).tolist()})
        gltf['materials'].append({'name': m, 'pbrMetallicRoughness': {'baseColorFactor': srgb_to_linear(colours[m]),
                                  'metallicFactor': 0.0, 'roughnessFactor': 1.0}, 'doubleSided': True})
        gltf['meshes'].append({'name': m, 'primitives': [{'attributes': {'POSITION': len(gltf['accessors']) - 1},
                                                          'material': len(gltf['materials']) - 1, 'mode': 4}]})
        gltf['nodes'].append({'mesh': len(gltf['meshes']) - 1, 'name': m})
        gltf['nodes'][0]['children'].append(len(gltf['nodes']) - 1)
    gltf['buffers'] = [{'byteLength': len(blob)}]
    text = json.dumps(gltf, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    blob += b'\0' * (-len(blob) % 4)
    body = struct.pack('<I4s', len(text), b'JSON') + text + struct.pack('<I4s', len(blob), b'BIN\0') + blob
    data = struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body
    path.write_bytes(data)
    return len(data)


def read_glb(path):
    """(gltf json, {material: (N*3, 3) float32 positions in glTF axes}, {material: hex}) of a GLB written above
    (or any simple non-indexed / indexed GLB without node transforms)."""
    data = path.read_bytes()
    magic, version, length = struct.unpack_from('<4sII', data, 0)
    if magic != b'glTF':
        raise ValueError('not a GLB file')
    jlen, jtype = struct.unpack_from('<I4s', data, 12)
    gltf = json.loads(data[20:20 + jlen])
    off = 20 + jlen
    blen, btype = struct.unpack_from('<I4s', data, off)
    bin_ = data[off + 8: off + 8 + blen]
    out, cols = {}, {}
    comp = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
    width = {'VEC3': 3, 'SCALAR': 1, 'VEC2': 2, 'VEC4': 4}

    def acc(i):
        a = gltf['accessors'][i]
        bv = gltf['bufferViews'][a['bufferView']]
        dt = comp[a['componentType']]
        n = a['count'] * width[a['type']]
        arr = np.frombuffer(bin_, dtype=dt, count=n, offset=bv.get('byteOffset', 0) + a.get('byteOffset', 0))
        return arr.reshape(a['count'], width[a['type']]) if width[a['type']] > 1 else arr

    for mesh in gltf.get('meshes', []):
        for prim in mesh['primitives']:
            pos = acc(prim['attributes']['POSITION']).astype(np.float64)
            if 'indices' in prim:
                pos = pos[acc(prim['indices']).astype(np.int64)]
            mi = prim.get('material')
            mat = gltf['materials'][mi] if mi is not None else {'name': 'default'}
            name = mat.get('name', f'm{mi}')
            f = mat.get('pbrMetallicRoughness', {}).get('baseColorFactor', [0.8, 0.8, 0.8, 1])
            lin = np.array(f[:3])
            srgb = np.where(lin > 0.0031308, 1.055 * lin ** (1 / 2.4) - 0.055, lin * 12.92)
            cols[name] = '#' + ''.join(f'{int(round(min(1, max(0, v)) * 255)):02x}' for v in srgb)
            out[name] = np.concatenate([out[name], pos]) if name in out else pos
    return gltf, out, cols
