"""Sydney Opera House, Sydney. Evidence: OSM relation/9596872 (footprint, 5 levels, roof:shape=many) and its
roof building:parts (ridge strips of the Concert Hall and restaurant, north glass foyer outlines), Wikimedia Commons
photos (podium walls, shells, glass), Esri World Imagery (shell layout, steps, colours).

Massing notes
- Podium: the OSM footprint, 12 m (OSM 5 levels ~16 m incl. hall bases; neighbouring podium/broadwalk ways are
  tagged 12 m). Pinkish-beige precast granite panels with vertical ribs (photo 72650550).
- Monumental steps: the south band of the footprint east of the restaurant, about 26 m deep, rising 0 -> 12 m
  (satellite: banded paving between edge 31 and the south tips of the shells).
- Concert Hall (west): axis along the OSM ridge strips (x ~ -14), south tip at y ~ -47, north glass foyer arc from
  OSM way/690624100. Three nested north-facing shell pairs rising southwards + one south-facing back shell.
- Joan Sutherland Theatre (east): same scheme, ~10 % smaller, axis tilted ~18 deg east (satellite), north foyer
  arc from OSM way/690624152.
- Bennelong restaurant (SW): two small back-to-back shells along OSM ridge relation/9596880.
- Shells: white tiles; highest shell ~67 m above sea level -> ~63 m above the forecourt (public figure).
- Unknown/guessed: exact shell apex positions and heights of the lower shells, the hall base walls under the shells.
"""
from tb.api import *

m = Model(__file__, 'Sydney Opera House', city='Sydney',
          colors={'wall': '#c7a88c', 'trim': '#d6bea4', 'roof': '#efede6', 'roof_flat': '#cdb59c',
                  'glass': '#2e3b44', 'frame': '#8a7c70', 'step': '#d2bba2'},
          evidence=[{'type': 'photo', 'source': 'Wikimedia Commons', 'title': 'File:Exterior of Sydney Opera House.jpg',
                     'used_for': 'podium wall ribs and colour, shell nesting, glass mouths'},
                    {'type': 'photo', 'source': 'Wikimedia Commons',
                     'title': "File:\"Shells\" - The Sydney Opera House's iconic roof (visitors digitally removed) (16428795197).jpg",
                     'used_for': 'shell colour and edges'},
                    {'type': 'imagery', 'source': 'Esri World Imagery',
                     'used_for': 'shell layout, steps, restaurant, paving colour'}],
          limits='Shells are simplified curved triangles, not Utzon\'s exact spherical geometry; lower shell '
                 'heights, apex positions and the hall walls under the shells are estimated. Broadwalk and '
                 'forecourt around the podium are not modelled.')
rim = m.color('shell_rim', '#e3dccb')      # cream ribbed edge of each shell (photos)
soffit = m.color('soffit', '#d8cfbf')      # underside: precast concrete ribs (photos)

fp = m.footprint('osm')
PODIUM = 12.0
N = 7 if m.lod >= 2 else (5 if m.lod == 1 else 4)   # shell patch subdivisions

# ---------------------------------------------------------------- steps + podium
a31, b31 = (-64.52, -70.92), (19.34, -90.71)          # edge 31, the south front
ex = np.array(b31) - np.array(a31); L31 = float(np.linalg.norm(ex)); ex /= L31
ny = np.array([-ex[1], ex[0]])                         # inward (north-ish)
def P31(s, d):
    p = np.array(a31) + ex * s + ny * d
    return (float(p[0]), float(p[1]))
S0, S1, DEPTH = 35.0, L31 + 20, 26.0                   # steps east of the restaurant (satellite)
steps_zone = clip(fp, ring([P31(S0, -5), P31(S1, -5), P31(S1, DEPTH), P31(S0, DEPTH)]))
podium = subtract(fp, steps_zone)
m.prism('wall', podium, 0, PODIUM, top='roof_flat')
nst = 12 if m.lod >= 1 else 6
for k in range(nst):
    band_ = clip(steps_zone, ring([P31(S0 - 1, DEPTH * k / nst - 5 * (k == 0)), P31(S1, DEPTH * k / nst - 5 * (k == 0)),
                                   P31(S1, DEPTH * (k + 1) / nst), P31(S0 - 1, DEPTH * (k + 1) / nst)]))
    if not band_.is_empty and band_.area > 1:
        m.prism('step', band_, 0, PODIUM * (k + 1) / nst)

# vertical ribs + coping on the podium walls (photo: fluted precast granite panels)
for e in m.edges(podium):
    if e['len'] < 3:
        continue
    F = m.wall(e['a'], e['b'], e['n'], z0=0)
    pitch = 3.2 if m.lod >= 2 else 6.4
    for c in bays(1.0, F.L - 1.0, pitch):
        F.slab('trim', c - 0.25, c + 0.25, 0.4, PODIUM - 0.6, 0.22, top=True)
    F.slab('trim', 0, F.L, PODIUM - 0.6, PODIUM, 0.3, top=True, bottom=True)

# ---------------------------------------------------------------- shells
def shell(O, ang, u_back, u_feet, u_apex, hw, h, z0=PODIUM, mouth=None, t=0.7):
    """A pair of curved triangular half-shells meeting at a ridge.
    Local frame: u along the hall axis (bearing `ang` deg from north), v to the right, z up.
    B = ridge foot (u_back), T = apex (u_apex, height h), feet at (u_feet, +-hw). `mouth` = extra
    ground points (world xy, left->right) the glass mouth fans down to (north foyers)."""
    a = math.radians(ang)
    du = np.array([math.sin(a), math.cos(a), 0.0]); dv = np.array([math.cos(a), -math.sin(a), 0.0])
    O3 = np.array([O[0], O[1], 0.0])
    W = lambda u, v, z: O3 + du * u + dv * v + np.array([0, 0, z])
    f = 1.0 if u_apex > u_back else -1.0
    H = h - z0
    edges_front = {}
    for sg in (-1.0, 1.0):
        B, T, Lf = np.array([u_back, 0, z0]), np.array([u_apex, 0, h]), np.array([u_feet, sg * hw, z0])
        oBT = np.array([-f * 0.12 * abs(u_apex - u_back), 0, 0.18 * H])
        oTL = np.array([f * 0.16 * abs(u_apex - u_feet), sg * 0.04 * hw, 0.06 * H])
        oLB = np.array([0, sg * 0.08 * hw, 0])
        oC = np.array([0, sg * 0.10 * hw, 0.05 * H])
        def S(b0, b1, b2):
            p = b0 * B + b1 * T + b2 * Lf + 4 * b0 * b1 * oBT + 4 * b1 * b2 * oTL + 4 * b2 * b0 * oLB + 27 * b0 * b1 * b2 * oC
            return W(*p)
        # grid on the triangle: row i (0..N) from the base edge LB (b1=0) to the apex (b1=1)
        G = {}
        for i in range(N + 1):
            for j in range(N - i + 1):
                b1 = i / N; b2 = j / N; b0 = 1 - b1 - b2
                G[i, j] = S(max(b0, 0), b1, b2)
        def nrm(i, j):
            e = 1e-3
            b1, b2 = i / N, j / N
            p = S(1 - b1 - b2, b1, b2)
            pa = S(1 - b1 - b2 - e, b1 + e, b2) - p
            pb = S(1 - b1 - b2 - e, b1, b2 + e) - p
            n = np.cross(pa, pb); n /= (np.linalg.norm(n) + 1e-12)
            return n
        # outward = away from the hall axis and up
        out_ref = dv * sg + np.array([0, 0, 0.6])
        n0 = nrm(N // 3, N // 3)
        flip = float(np.dot(n0, out_ref)) < 0
        I = {k: G[k] - t * (-nrm(*k) if flip else nrm(*k)) for k in G}   # inner layer
        tris = []
        for i in range(N):
            for j in range(N - i):
                tris.append(((i, j), (i + 1, j), (i, j + 1)))
                if j < N - i - 1:
                    tris.append(((i + 1, j), (i + 1, j + 1), (i, j + 1)))
        for a_, b_, c_ in tris:
            pa, pb, pc = G[a_], G[b_], G[c_]
            if flip:
                pb, pc = pc, pb
            m.tri('roof', tuple(pa), tuple(pb), tuple(pc))
            qa, qb, qc = I[a_], I[b_], I[c_]
            if not flip:
                qb, qc = qc, qb
            m.tri(soffit, tuple(qa), tuple(qb), tuple(qc))
        # rims: boundary loops (ridge j=0, front edge i+j=N, base i=0)
        def rimstrip(keys, role):
            for k1, k2 in zip(keys, keys[1:]):
                o1, o2, i1, i2 = G[k1], G[k2], I[k1], I[k2]
                quad = [o1, o2, i2, i1]
                nq = np.cross(quad[1] - quad[0], quad[3] - quad[0])
                mid = sum(quad) / 4
                cen = W((u_back + u_apex) / 2, sg * hw * 0.3, z0 + H * 0.3)
                if np.dot(nq, mid - cen) < 0:
                    quad = quad[::-1]
                m.quad(role, *map(tuple, quad))
        ridge = [(i, 0) for i in range(N + 1)]
        front = [(N - j, j) for j in range(N + 1)]
        base = [(0, j) for j in range(N + 1)]
        rimstrip(ridge, rim); rimstrip(front, rim); rimstrip(base, soffit)
        edges_front[sg] = [I[k] for k in front]            # apex -> foot, inner layer
    # glass mouth: fan from just inside the apex down the inner front edges (and the foyer arc)
    ap = W(u_apex - f * 2.0, 0, h - 2.5)
    pts = [p - du * f * 1.2 for p in edges_front[-1][::-1]]          # left foot -> apex
    pts = pts[:-1]
    right = [p - du * f * 1.2 for p in edges_front[1][1:]]           # apex side -> right foot
    seq = list(pts) + right                                       # left foot -> apex -> right foot
    if mouth:                                                      # foyer: also fan down to the glass arc
        seq = seq + [np.array([x, y, z0]) for x, y in reversed(mouth)] + [seq[0]]
    for p, q in zip(seq, seq[1:]):
        glass_tri(ap, p, q)

def glass_tri(a, b, c):
    a, b, c = map(np.asarray, (a, b, c))
    n = np.cross(b - a, c - a); n = n / (np.linalg.norm(n) + 1e-12) * 0.08
    m.tri('glass', tuple(a), tuple(b), tuple(c))
    m.tri('glass', tuple(a - n), tuple(c - n), tuple(b - n))

def axis(p, q):
    """origin and bearing (deg from north) of the line p -> q"""
    return p, math.degrees(math.atan2(q[0] - p[0], q[1] - p[1]))

# foyer glass arcs: outer edges of the OSM glass roof parts (way/690624100, way/690624152), west -> east
arc_ch = [(-36.18, 83.17), (-28.72, 84.82), (-21.14, 85.77), (-13.52, 86.05), (-6.55, 85.68), (0.35, 84.74),
          (7.16, 83.23), (13.81, 81.16)]
arc_jst = [(36.21, 67.78), (42.8, 67.23), (49.24, 65.79), (55.42, 63.49), (60.06, 61.08), (64.41, 58.21),
           (68.42, 54.87), (71.82, 51.13)]

# Concert Hall: south tip (-14,-47) (satellite), ridge strips along x ~ -14 (OSM), foyer to y ~ 86
O, ang = axis((-15.5, -47.0), (-10.0, 86.0))
shell(O, ang, 40, 22, 0, 19, 40)                       # south-facing back shell over the stairs
shell(O, ang, 12, 52, 86, 26, PODIUM + 51)             # tallest, ~63 m
shell(O, ang, 42, 76, 104, 25, PODIUM + 40)
shell(O, ang, 66, 96, 118, 23, PODIUM + 28, mouth=arc_ch)

# Joan Sutherland Theatre: south tip (16,-36), foyer arc centre ~ (55,62) (satellite + OSM)
O, ang = axis((16.0, -36.0), (52.0, 64.0))
shell(O, ang, 36, 20, 0, 17, 36)
shell(O, ang, 11, 47, 78, 23, PODIUM + 46)
shell(O, ang, 38, 69, 94, 22, PODIUM + 36)
shell(O, ang, 60, 87, 106, 20, PODIUM + 25, mouth=arc_jst)

# Bennelong restaurant: OSM ridge relation/9596880 (-36,-25) -> (-46,-66)
O, ang = axis((-36.0, -25.0), (-46.5, -68.0))
shell(O, ang, 20, 32, 46, 11, PODIUM + 17)             # faces south-west over the quay
shell(O, ang, 26, 14, 2, 9, PODIUM + 12)              # small back shell facing north

m.save()
