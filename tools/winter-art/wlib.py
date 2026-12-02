"""Shared helpers for the Civ3 winter art tools."""
import numpy as np
from PIL import Image

MAGENTA = (255, 0, 255)
GREEN = (0, 255, 0)


def load(path):
    im = Image.open(path)
    idx = np.array(im)
    pal = np.array(im.getpalette()[:768], dtype=np.uint8).reshape(-1, 3)
    rgb = pal[idx].astype(np.float32) / 255.0
    # Firaxis city art: index 255 (magenta) is the background; some originals put
    # opaque content on index 254, so 254 is NOT treated as transparent on input.
    trans = idx == 255
    # also any pixel whose RGB is exactly magenta / green
    m = (rgb[..., 0] == 1) & (rgb[..., 1] == 0) & (rgb[..., 2] == 1)
    g = (rgb[..., 0] == 0) & (rgb[..., 1] == 1) & (rgb[..., 2] == 0)
    trans = trans | m | g
    return im, idx, pal, rgb, trans


def hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = rgb.max(-1)
    mn = rgb.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    nz = d > 1e-6
    rr = (mx == r) & nz
    gg = (mx == g) & nz & ~rr
    bb = nz & ~rr & ~gg
    h[rr] = ((g - b)[rr] / d[rr]) % 6
    h[gg] = ((b - r)[gg] / d[gg]) + 2
    h[bb] = ((r - g)[bb] / d[bb]) + 4
    s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0)
    return h * 60.0, s, mx


def luma(rgb):
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def to_png(rgb, trans, path, scale=1, bg="checker"):
    out = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8).copy()
    h, w = trans.shape
    if bg == "checker":
        yy, xx = np.mgrid[0:h, 0:w]
        chk = (((yy // 8) + (xx // 8)) % 2) * 40 + 90
        out[trans] = np.stack([chk] * 3, -1)[trans]
    elif bg is not None:
        out[trans] = bg
    im = Image.fromarray(out)
    if scale > 1:
        im = im.resize((w * scale, h * scale), Image.NEAREST)
    im.save(path)
