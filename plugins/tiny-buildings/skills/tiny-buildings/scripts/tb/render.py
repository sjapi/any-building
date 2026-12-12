"""A small software renderer for self-check previews: numpy z-buffer, flat shading, a sun with a shadow map.
No GPU, no browser. Views: hero (3/4 perspective), north / east / south / west (orthographic elevations seen from
that side, slightly from above) and top (orthographic plan).
"""
import math

import numpy as np
from PIL import Image, ImageDraw

SKY_TOP, SKY_BOTTOM = np.array([206, 222, 232]), np.array([243, 240, 233])
GROUND = '#d6d0c2'
SUN = np.array([-0.45, -0.62, 0.64])          # from south-west, fairly high (direction towards the sun)
SUN = SUN / np.linalg.norm(SUN)


def hex_rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def to_lin(c):
    c = c / 255.0
    return np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c > 0.0031308, 1.055 * c ** (1 / 2.4) - 0.055, c * 12.92) * 255


def raster(sx, sy, key, W, H):
    """sx, sy, key: (T, 3) screen coords and a depth key (smaller = nearer, linear in screen space).
    Returns (zbuf, tri id, barycentrics) per pixel."""
    T = len(sx)
    zbuf = np.full(W * H, np.inf)
    ids = np.full(W * H, -1, np.int64)
    bary = np.zeros((W * H, 3), np.float32)
    if T == 0:
        return zbuf, ids, bary
    x0 = np.clip(np.floor(sx.min(1)), 0, W).astype(np.int64)
    x1 = np.clip(np.ceil(sx.max(1)), 0, W).astype(np.int64)
    y0 = np.clip(np.floor(sy.min(1)), 0, H).astype(np.int64)
    y1 = np.clip(np.ceil(sy.max(1)), 0, H).astype(np.int64)
    area = (sx[:, 1] - sx[:, 0]) * (sy[:, 2] - sy[:, 0]) - (sx[:, 2] - sx[:, 0]) * (sy[:, 1] - sy[:, 0])
    ok = (x1 > x0) & (y1 > y0) & (np.abs(area) > 1e-9)
    # items: (triangle, tile origin x, y, tile size) - big triangles are split into 64 px tiles
    items = []
    size = np.maximum(x1 - x0, y1 - y0)
    for S in (2, 4, 8, 16, 32, 64):
        sel = np.where(ok & (size <= S) & (size > S // 2 if S > 2 else True))[0]
        if len(sel):
            items.append((S, sel, x0[sel], y0[sel]))
    big = np.where(ok & (size > 64))[0]
    if len(big):
        ts, tx, ty = [], [], []
        for t in big:
            for yy in range(y0[t], y1[t], 64):
                for xx in range(x0[t], x1[t], 64):
                    ts.append(t)
                    tx.append(xx)
                    ty.append(yy)
        items.append((64, np.array(ts), np.array(tx), np.array(ty)))
    for S, tri, ox, oy in items:
        g = np.arange(S)
        gx, gy = np.meshgrid(g, g)
        gx, gy = gx.ravel(), gy.ravel()
        B = max(1, 1_500_000 // (S * S))
        for c0 in range(0, len(tri), B):
            t = tri[c0:c0 + B]
            px = ox[c0:c0 + B, None] + gx[None, :]
            py = oy[c0:c0 + B, None] + gy[None, :]
            m = (px < x1[t, None]) & (py < y1[t, None])
            cx, cy = px + 0.5, py + 0.5
            X, Y = sx[t], sy[t]
            a = area[t][:, None]
            w0 = ((X[:, 1, None] - cx) * (Y[:, 2, None] - cy) - (X[:, 2, None] - cx) * (Y[:, 1, None] - cy)) / a
            w1 = ((X[:, 2, None] - cx) * (Y[:, 0, None] - cy) - (X[:, 0, None] - cx) * (Y[:, 2, None] - cy)) / a
            w2 = 1 - w0 - w1
            m &= (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not m.any():
                continue
            K = key[t]
            z = w0 * K[:, 0, None] + w1 * K[:, 1, None] + w2 * K[:, 2, None]
            pix = (py * W + px)[m]
            zz = z[m]
            tt = np.broadcast_to(t[:, None], m.shape)[m]
            np.minimum.at(zbuf, pix, zz)
            win = zz <= zbuf[pix]
            ids[pix[win]] = tt[win]
            bary[pix[win]] = np.stack([w0[m][win], w1[m][win], w2[m][win]], 1)
    return zbuf, ids, bary


def look(eye, target, up=(0, 0, 1)):
    f = np.array(target, float) - np.array(eye, float)
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    if np.linalg.norm(r) < 1e-6:
        r = np.cross(f, (0, 1, 0))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return r, u, f


def project(V, eye, target, W, H, ortho, fov=30.0, up=(0, 0, 1), fit=None, margin=0.88):
    """V (N, 3) -> screen x, y, key, invw. `fit` points decide the zoom so they fill `margin` of the frame."""
    r, u, f = look(eye, target, up)
    eye = np.array(eye, float)

    def cam(P):
        d = P - eye
        return d @ r, d @ u, d @ f
    fx, fy, fz = cam(fit if fit is not None else V)
    if ortho:
        cx, cy = (fx.max() + fx.min()) / 2, (fy.max() + fy.min()) / 2
        scale = margin * min(W / max(1e-6, fx.max() - fx.min()), H / max(1e-6, fy.max() - fy.min()))
        X, Y, Z = cam(V)
        return W / 2 + (X - cx) * scale, H / 2 - (Y - cy) * scale, Z, np.ones_like(Z)
    tx, ty = fx / fz, fy / fz
    cx, cy = (tx.max() + tx.min()) / 2, (ty.max() + ty.min()) / 2
    scale = margin * min(W / max(1e-6, tx.max() - tx.min()), H / max(1e-6, ty.max() - ty.min()))
    X, Y, Z = cam(V)
    Z = np.maximum(Z, 1e-3)
    return W / 2 + (X / Z - cx) * scale, H / 2 - (Y / Z - cy) * scale, -1.0 / Z, 1.0 / Z


def render(tris_by_mat, colours, path, view='hero', size=(1024, 768), ss=2, label=None, hero=(215, 28)):
    """tris_by_mat: {material: (N, 3, 3) ENU positions}. Writes a JPG."""
    W, H = size[0] * ss, size[1] * ss
    mats = [m for m in tris_by_mat if len(tris_by_mat[m])]
    P = np.concatenate([np.asarray(tris_by_mat[m], float).reshape(-1, 3, 3) for m in mats])
    col = np.concatenate([np.repeat(to_lin(hex_rgb(colours[m]))[None], len(tris_by_mat[m]), 0) for m in mats])
    lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
    ctr = (lo + hi) / 2
    ext = hi - lo
    R = float(np.linalg.norm(ext)) / 2 + 1
    # ground
    g = max(ext[0], ext[1]) * 0.5 + max(6.0, ext[2] * 0.9)
    ns = 48
    ring = [(ctr[0] + g * math.cos(2 * math.pi * k / ns), ctr[1] + g * math.sin(2 * math.pi * k / ns)) for k in range(ns)]
    gz = lo[2] - 0.02
    gt = np.array([[[ctr[0], ctr[1], gz], [*ring[k], gz], [*ring[(k + 1) % ns], gz]] for k in range(ns)])
    gq = gt.reshape(-1, 3)
    P = np.concatenate([P, gt])
    col = np.concatenate([col, np.repeat(to_lin(hex_rgb(GROUND))[None], ns, 0)])
    nb = len(P) - ns
    box = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    tgt = ctr.copy()
    ortho = view != 'hero'
    up = (0, 0, 1)
    if view == 'hero':
        az, el = math.radians(hero[0]), math.radians(hero[1])
    elif view == 'top':
        az, el = 0.0, math.radians(89.9)
        up = (0, 1, 0)
    else:
        az = math.radians({'north': 0, 'east': 90, 'south': 180, 'west': 270}[view])
        el = math.radians(12)
    d = R * 3.2
    eye = tgt + d * np.array([math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)])
    V = P.reshape(-1, 3)
    sx, sy, key, invw = project(V, eye, tgt, W, H, ortho, up=up, fit=box)
    T = len(P)
    sx, sy, key, invw = sx.reshape(T, 3), sy.reshape(T, 3), key.reshape(T, 3), invw.reshape(T, 3)
    zbuf, ids, bary = raster(sx, sy, key, W, H)
    # shadow map from the sun (orthographic)
    SW = 2048
    seye = ctr + SUN * R * 4
    shadow_tips = box - SUN[None] * ((box[:, 2] - lo[2]) / SUN[2])[:, None]
    sfit = np.concatenate([box, shadow_tips])
    lx, ly, lkey, _ = project(V, seye, ctr, SW, SW, True, up=(0, 0, 1), fit=sfit, margin=0.98)
    lr, lu, lf = look(seye, ctr)
    szb, _, _ = raster(lx.reshape(T, 3)[:nb], ly.reshape(T, 3)[:nb], lkey.reshape(T, 3)[:nb], SW, SW)
    szb = szb.reshape(SW, SW)
    # light projection parameters to map world -> shadow map
    fit_pts = sfit - seye
    fx, fy = fit_pts @ lr, fit_pts @ lu
    lcx, lcy = (fx.max() + fx.min()) / 2, (fy.max() + fy.min()) / 2
    lscale = 0.98 * min(SW / (fx.max() - fx.min()), SW / (fy.max() - fy.min()))
    # shade
    hit = ids >= 0
    img = np.zeros((W * H, 3))
    yy = np.repeat(np.arange(H), W) / H
    sky = (SKY_TOP[None] * (1 - yy[:, None]) + SKY_BOTTOM[None] * yy[:, None])
    img[:] = sky
    tid = ids[hit]
    b = bary[hit].astype(float)
    iw = invw[tid]
    wts = b * iw
    wts /= wts.sum(1, keepdims=True)
    world = np.einsum('nk,nkd->nd', wts, P[tid])
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    nrm = np.cross(e1, e2)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    N = nrm[tid]
    to_eye = (eye[None] - world) if not ortho else np.repeat((eye - tgt)[None], len(world), 0)
    flip = np.einsum('nd,nd->n', N, to_eye) < 0
    N[flip] *= -1
    ndl = np.clip(N @ SUN, 0, 1)
    # shadow test
    q = world + N * 0.08 - seye
    u = (q @ lr - lcx) * lscale + SW / 2
    v = SW / 2 - (q @ lu - lcy) * lscale
    dep = q @ lf
    lit = np.ones(len(world))
    acc = np.zeros(len(world))
    for ox, oy in ((-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6)):
        ui = np.clip((u + ox).astype(int), 0, SW - 1)
        vi = np.clip((v + oy).astype(int), 0, SW - 1)
        inside = (u + ox >= 0) & (u + ox < SW) & (v + oy >= 0) & (v + oy < SW)
        acc += (dep <= szb[vi, ui] + 0.15) | ~inside
    lit = acc / 4
    amb = 0.5 + 0.14 * np.clip(N[:, 2], -1, 1)
    c = col[tid] * (amb + 0.62 * ndl * lit)[:, None]
    img[hit] = to_srgb(c)
    out = Image.fromarray(img.reshape(H, W, 3).astype(np.uint8), 'RGB')
    if ss > 1:
        out = out.resize(size, Image.LANCZOS)
    if label:
        d = ImageDraw.Draw(out)
        d.rectangle([0, size[1] - 22, size[0], size[1]], fill=(250, 248, 243))
        d.text((8, size[1] - 17), label, fill=(70, 70, 70))
    out.save(path, quality=88)
    return path


def from_glb_arrays(arrs):
    """read_glb positions (glTF axes) -> ENU (N, 3, 3) per material."""
    out = {}
    for m, pos in arrs.items():
        p = np.stack([pos[:, 0], -pos[:, 2], pos[:, 1]], 1)
        out[m] = p.reshape(-1, 3, 3)
    return out
