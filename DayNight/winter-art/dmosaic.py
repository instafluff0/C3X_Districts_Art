"""Review mosaic: only non-empty cells, each as [current | winter] on its terrain tile, 2x.

usage: dmosaic.py <new_dir> <dest.png> [hour] name ...
"""
import os, sys, glob
import numpy as np
from PIL import Image, ImageDraw
from wlib import load
import preview
from dpreview import geom, cur_path, TW, TH

new_dir, dest = sys.argv[1], sys.argv[2]
hour = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3].isdigit() else "1200"
names = sys.argv[4:] if hour == sys.argv[3] else sys.argv[3:]
tiles = [preview.terrain_tile("xggc.pcx", c, r, hour=hour) for (c, r) in [(0, 0), (1, 1), (3, 0), (4, 2)]]
PADX, PADY = 8, 8


def cell_img(name, rgb, trans, r, c):
    cw, ch = geom(name, trans.shape)
    W, H = cw + 2 * PADX, ch + 2 * PADY
    bg = preview.field(W, H, tiles[1:])
    ox, oy = (cw - TW) // 2, ch - TH - ((ch - TH) // 2 if cw == 176 else 0)
    t, tm = tiles[0]
    bg[PADY + oy:PADY + oy + TH, PADX + ox:PADX + ox + TW][tm] = t[tm]
    cell = rgb[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
    m = ~trans[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
    bg[PADY:PADY + ch, PADX:PADX + cw][m] = cell[m]
    return bg


rows = []
for n in names:
    _, _, _, a, at = load(cur_path(n, hour))
    nd = new_dir if hour == "1200" else os.path.join(new_dir, hour)
    npath = [p for p in glob.glob(f"{nd}/*") if os.path.splitext(os.path.basename(p))[0] == n][0]
    _, _, _, b, bt = load(npath)
    cw, ch = geom(n, at.shape)
    A8, B8 = (a * 255).astype(np.uint8), (b * 255).astype(np.uint8)
    pairs = []
    for r in range(at.shape[0] // ch):
        for c in range(at.shape[1] // cw):
            if (~at[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]).sum() < 30:
                continue
            pairs.append(np.concatenate([cell_img(n, A8, at, r, c), np.full((ch + 2 * PADY, 2, 3), 255, np.uint8),
                                         cell_img(n, B8, bt, r, c), np.full((ch + 2 * PADY, 6, 3), 20, np.uint8)], 1))
    per = 4 if cw == 128 else 3
    for i in range(0, len(pairs), per):
        chunk = pairs[i:i + per]
        row = np.concatenate(chunk, 1)
        rows.append((f"{n} [{i // per}]", row))
W = max(r.shape[1] for _, r in rows)
blocks = []
for lab, r in rows:
    pad = np.full((r.shape[0], W - r.shape[1], 3), 20, np.uint8)
    blk = np.concatenate([r, pad], 1)
    head = np.full((12, W, 3), 20, np.uint8)
    blocks += [head, blk]
img = Image.fromarray(np.concatenate(blocks, 0))
img = img.resize((img.width * 2, img.height * 2), Image.NEAREST)
d = ImageDraw.Draw(img)
y = 0
for (lab, r), _ in zip(rows, range(len(rows))):
    d.text((4, y + 4), lab + "   (current | WINTER)", fill=(255, 220, 120))
    y += (12 + r.shape[0]) * 2
img.save(dest)
print(dest, img.size)
