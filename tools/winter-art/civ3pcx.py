"""Civ3-compliant 8-bit PCX writing for city art.

Rules enforced:
  * 256-entry palette, 8bpp, 1 plane, RLE (PCX v5) — same as Firaxis files.
  * Index 254 = #00FF00 and index 255 = #FF00FF, reserved for transparency.
  * Opaque pixels only ever use indices 0..253.
  * Transparent pixels use 255 (as in the original Firaxis city sheets).
  * No palette entry in 0..253 equals magenta, green, or any day/night light-key colour
    (civ3_city_lights.py matches light keys by exact RGB).
"""
import numpy as np
from PIL import Image
from scipy.cluster.vq import kmeans2
from scipy.spatial import cKDTree

GREEN = (0, 255, 0)
MAGENTA = (255, 0, 255)
# From tools/daynight/generate.sh LIGHT_KEYS
LIGHT_KEYS = [
    (0xF6, 0x91, 0x5E), (0xFE, 0xF5, 0x00), (0x00, 0xFE, 0xFF), (0xE4, 0x08, 0x0A),
    (0xBD, 0x15, 0xD0), (0x2D, 0x9C, 0x01), (0xFF, 0x25, 0xC8), (0x0A, 0x02, 0xEB),
    (0x82, 0x62, 0xED),
]
FORBIDDEN = set([GREEN, MAGENTA] + LIGHT_KEYS)
NCOL = 254


def build_palette(px, ncol=NCOL, iters=12, seed=0):
    """px: (N,3) uint8 opaque pixels. Returns (ncol,3) uint8 palette."""
    uniq, counts = np.unique(px, axis=0, return_counts=True)
    if len(uniq) <= ncol:
        pal = np.zeros((ncol, 3), np.uint8)
        pal[:len(uniq)] = uniq
        # pad with copies of the most common colour (unused slots)
        pal[len(uniq):] = uniq[np.argmax(counts)]
        return pal, len(uniq)
    # seed with Pillow median cut over the opaque pixels
    strip = Image.fromarray(px.reshape(1, -1, 3))
    q = strip.quantize(colors=ncol, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    seedpal = np.array(q.getpalette()[:ncol * 3], np.float64).reshape(-1, 3)
    # weighted Lloyd iterations over unique colours (perceptual-ish weights)
    wv = np.array([0.30, 0.59, 0.11]) ** 0.5 * 1.7
    X = uniq.astype(np.float64) * wv
    C = seedpal * wv
    for _ in range(iters):
        lab = cKDTree(C).query(X)[1]
        sums = np.zeros_like(C)
        np.add.at(sums, lab, X * counts[:, None])
        cnt = np.bincount(lab, weights=counts, minlength=len(C))
        nz = cnt > 0
        C[nz] = sums[nz] / cnt[nz, None]
        # re-seed empty clusters at the worst-represented colours
        if (~nz).any():
            d = cKDTree(C[nz]).query(X)[0] * counts
            worst = np.argsort(-d)[: (~nz).sum()]
            C[~nz] = X[worst]
    pal = np.clip(np.round(C / wv), 0, 255).astype(np.uint8)
    return pal, ncol


def sanitize_palette(pal):
    pal = pal.copy()
    for i in range(len(pal)):
        while tuple(int(v) for v in pal[i]) in FORBIDDEN:
            # nudge one step toward mid-grey on the first channel that can move
            for c in range(3):
                if pal[i, c] > 128:
                    pal[i, c] -= 1
                    break
                elif pal[i, c] < 128:
                    pal[i, c] += 1
                    break
    return pal


def quantize_sheet(rgb_u8, trans):
    """rgb_u8: (H,W,3) uint8, trans: (H,W) bool. Returns (idx uint8, palette (256,3) uint8)."""
    op = ~trans
    px = rgb_u8[op]
    pal254, _ = build_palette(px)
    pal254 = sanitize_palette(pal254)
    wv = np.array([0.30, 0.59, 0.11]) ** 0.5 * 1.7
    lab = cKDTree(pal254.astype(np.float64) * wv).query(px.astype(np.float64) * wv)[1]
    idx = np.full(trans.shape, 255, np.uint8)
    idx[op] = lab.astype(np.uint8)
    pal = np.zeros((256, 3), np.uint8)
    pal[:NCOL] = pal254
    pal[254] = GREEN
    pal[255] = MAGENTA
    return idx, pal


def _rle_line(line):
    out = bytearray()
    i, n = 0, len(line)
    while i < n:
        v = line[i]
        j = i + 1
        while j < n and line[j] == v and j - i < 63:
            j += 1
        run = j - i
        if run > 1 or v >= 0xC0:
            out += bytes((0xC0 | run, v))
        else:
            out.append(v)
        i = j
    return out


def save_pcx(path, idx, pal, template_path):
    """Write an 8bpp PCX reusing the template's 128-byte header verbatim (Firaxis
    dpi/screen fields etc.). RLE runs never cross scanlines; pad bytes = 0xFF
    (transparent), exactly like the Firaxis originals."""
    import struct
    with open(template_path, "rb") as f:
        hdr = bytearray(f.read(128))
    xmin, ymin, xmax, ymax = struct.unpack("<4H", hdr[4:12])
    w, h = xmax - xmin + 1, ymax - ymin + 1
    bpl = struct.unpack("<H", hdr[66:68])[0]
    assert (h, w) == idx.shape, f"template {w}x{h} vs image {idx.shape[1]}x{idx.shape[0]}"
    assert hdr[3] == 8 and hdr[65] == 1 and bpl >= w
    body = bytearray()
    pad = bytes([0xFF]) * (bpl - w)
    for y in range(h):
        body += _rle_line(idx[y].tobytes() + pad)
    with open(path, "wb") as f:
        f.write(bytes(hdr))
        f.write(bytes(body))
        f.write(b"\x0c")
        f.write(pal.astype(np.uint8).reshape(-1).tobytes())


def validate(path, ref_trans=None, label=""):
    """Return list of problems (empty == compliant)."""
    probs = []
    with open(path, "rb") as f:
        raw = f.read()
    h = raw[:128]
    if h[0] != 10: probs.append("manufacturer != 10")
    if h[1] != 5: probs.append(f"version {h[1]} != 5")
    if h[2] != 1: probs.append("not RLE")
    if h[3] != 8: probs.append(f"bpp {h[3]} != 8")
    if h[65] != 1: probs.append(f"planes {h[65]} != 1")
    if raw[-769] != 0x0C: probs.append("missing 256-colour palette marker")
    im = Image.open(path)
    if im.mode != "P": probs.append(f"mode {im.mode}")
    idx = np.array(im)
    pal = np.array(im.getpalette()[:768], np.uint8).reshape(-1, 3)
    if tuple(pal[254]) != GREEN: probs.append(f"pal[254]={tuple(pal[254])} != #00FF00")
    if tuple(pal[255]) != MAGENTA: probs.append(f"pal[255]={tuple(pal[255])} != #FF00FF")
    for i in range(254):
        if tuple(int(v) for v in pal[i]) in FORBIDDEN:
            probs.append(f"pal[{i}]={tuple(pal[i])} is a reserved/light-key colour")
    if ref_trans is not None:
        t = idx >= 254
        if t.shape != ref_trans.shape:
            probs.append("size mismatch")
        else:
            if (t & ~ref_trans).any(): probs.append(f"{int((t & ~ref_trans).sum())} opaque px became transparent")
            if (~t & ref_trans).any(): probs.append(f"{int((~t & ref_trans).sum())} transparent px became opaque")
    return probs
