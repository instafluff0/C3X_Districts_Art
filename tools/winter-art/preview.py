"""Composite city sheets onto Winter terrain tiles: original (top) vs winter (bottom).

usage: preview.py <stock.PCX> <new.PCX> <out.png> [scale]
"""
import sys
import numpy as np
from PIL import Image
from paths import DN
from wlib import load

TW, TH = 128, 64


def terrain_tile(name="xggc.pcx", col=0, row=0, hour="1200"):
    im = Image.open(f"{DN}/Winter/{hour}/{name}")
    idx = np.array(im)
    rgb = np.array(im.convert("RGB"))
    x0, y0 = col * TW, row * TH
    t = rgb[y0:y0 + TH, x0:x0 + TW]
    m = idx[y0:y0 + TH, x0:x0 + TW] != 255
    m &= ~((t[..., 0] == 255) & (t[..., 1] == 0) & (t[..., 2] == 255))
    return t, m


def field(w, h, tiles):
    bg = np.zeros((h, w, 3), np.uint8)
    k = 0
    for j in range(-1, h // (TH // 2) + 2):
        for i in range(-1, w // TW + 2):
            x = i * TW + (j % 2) * (TW // 2)
            y = j * (TH // 2)
            t, m = tiles[k % len(tiles)]
            k += 1
            xs, ys = max(0, x), max(0, y)
            xe, ye = min(w, x + TW), min(h, y + TH)
            if xe <= xs or ye <= ys:
                continue
            sub_t = t[ys - y:ye - y, xs - x:xe - x]
            sub_m = m[ys - y:ye - y, xs - x:xe - x]
            reg = bg[ys:ye, xs:xe]
            reg[sub_m] = sub_t[sub_m]
    return bg


def compose(sheet_rgb, trans, tiles, cw=167, ch=95, pad=28):
    H, W = trans.shape
    ncol, nrow = W // cw, H // ch
    # place every cell on a tile centre of a lattice; cells spaced by 2 tiles
    sx, sy = 2 * TW, 2 * TH
    w = ncol * sx + pad
    h = nrow * sy + pad
    bg = field(w, h, tiles)
    for r in range(nrow):
        for c in range(ncol):
            cx = c * sx + TW // 2 + pad // 2 + (TW // 2)
            cy = r * sy + TH // 2 + pad // 2 + (TH // 2)
            x = cx - cw // 2
            y = cy - ch // 2 - 10
            cell = sheet_rgb[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            cm = ~trans[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            reg = bg[y:y + ch, x:x + cw]
            reg[cm] = cell[cm]
    return bg


def tiles_default():
    return [terrain_tile("xggc.pcx", c, r) for (c, r) in [(0, 0), (1, 1), (3, 0), (4, 2), (1, 3)]]


if __name__ == "__main__":
    orig_path, new_path, out_path = sys.argv[1:4]
    scale = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    tiles = tiles_default()
    _, _, _, o_rgb, o_tr = load(orig_path)
    _, _, _, n_rgb, n_tr = load(new_path)
    a = compose((o_rgb * 255).astype(np.uint8), o_tr, tiles)
    b = compose((n_rgb * 255).astype(np.uint8), n_tr, tiles)
    img = np.concatenate([a, np.full((6, a.shape[1], 3), 30, np.uint8), b], 0)
    im = Image.fromarray(img)
    if scale > 1:
        im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    im.save(out_path)
