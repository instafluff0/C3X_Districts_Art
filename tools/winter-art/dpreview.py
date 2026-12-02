"""District previews on Winter terrain: current (top) vs winter (bottom), one PNG per sheet.

usage: dpreview.py <new_dir> <dest_dir> [hour] [name ...]
  hour (default 1200): terrain + current art are taken from that hour; new art from <new_dir>
  (for hour != 1200, <new_dir> is a staged season dir and <new_dir>/<hour>/ is used).
"""
import os, sys, glob
import numpy as np
from PIL import Image, ImageDraw
from wlib import load
import preview
from districts import CONF, available

TW, TH = 128, 64
SCALE = int(os.environ.get("SCALE", "2"))


def geom(name, shape):
    rh = CONF[name][1].get("row_h", 64)
    cw = 176 if rh == 112 else 128
    return cw, rh


def cur_path(name, hour):
    root = CONF[name][0]
    hits = [p for p in glob.glob(f"{root}/Winter/{hour}/*") if os.path.splitext(os.path.basename(p))[0] == name]
    return hits[0]


def compose(name, rgb, trans, tiles, gap=(20, 14)):
    """Dense layout: every cell gets its own terrain diamond painted exactly under its tile
    footprint (so alignment is right), on a field of snow; cells packed with a small gap."""
    H, W = trans.shape
    cw, ch = geom(name, trans.shape)
    ncol, nrow = W // cw, H // ch
    gx, gy = gap
    w, h = ncol * (cw + gx) + gx, nrow * (ch + gy) + gy
    bg = preview.field(w, h, tiles[1:])
    ox, oy = (cw - TW) // 2, ch - TH - ((ch - TH) // 2 if cw == 176 else 0)
    t, tm = tiles[0]
    for r in range(nrow):
        for c in range(ncol):
            x, y = gx + c * (cw + gx), gy + r * (ch + gy)
            treg = bg[y + oy:y + oy + TH, x + ox:x + ox + TW]
            treg[tm] = t[tm]
            cell = rgb[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            m = ~trans[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            reg = bg[y:y + ch, x:x + cw]
            reg[m] = cell[m]
    return bg


def sheet(name, new_dir, dest, hour="1200"):
    tiles = [preview.terrain_tile("xggc.pcx", c, r, hour=hour) for (c, r) in [(0, 0), (1, 1), (3, 0), (4, 2), (1, 3)]]
    _, _, _, a, at = load(cur_path(name, hour))
    nd = new_dir if hour == "1200" else os.path.join(new_dir, hour)
    npath = [p for p in glob.glob(f"{nd}/*") if os.path.splitext(os.path.basename(p))[0] == name][0]
    _, _, _, b, bt = load(npath)
    A = compose(name, (a * 255).astype(np.uint8), at, tiles)
    B = compose(name, (b * 255).astype(np.uint8), bt, tiles)
    img = np.concatenate([A, np.full((4, A.shape[1], 3), 255, np.uint8), B], 0)
    im = Image.fromarray(img)
    im = im.resize((im.width * SCALE, im.height * SCALE), Image.NEAREST)
    d = ImageDraw.Draw(im)
    d.text((4, 2), f"{name} {hour} current", fill=(255, 255, 0))
    d.text((4, A.shape[0] * SCALE + 6), f"{name} {hour} WINTER", fill=(120, 200, 255))
    os.makedirs(dest, exist_ok=True)
    out = os.path.join(dest, f"{name}_{hour}.png")
    im.save(out)
    return out


if __name__ == "__main__":
    new_dir, dest = sys.argv[1], sys.argv[2]
    hour = sys.argv[3] if len(sys.argv) > 3 else "1200"
    names = sys.argv[4:] or available()
    for n in names:
        print(sheet(n, new_dir, dest, hour))
