"""Day-cycle strip: for chosen cells, stock vs new, at several hours, on that hour's terrain.

usage: cycle_sheet.py <new_season_dir> <stock_season_dir> <stock_1200_dir> <dest.png>
"""
import sys, numpy as np
from PIL import Image, ImageDraw
from wlib import load
import preview

new_dir, old_dir, old1200_dir, dest = sys.argv[1:5]
HOURS = ["0300", "0600", "0800", "1200", "1600", "1800", "2000", "2300"]
CELLS = [("rAMER", 1, 2, "rAMER medieval"), ("rROMAN", 0, 2, "rROMAN ancient"),
         ("rASIAN", 2, 2, "rASIAN industrial"), ("rEURO", 3, 2, "rEURO modern"),
         ("MIDEASTWALL", 1, 0, "MIDEASTWALL medieval")]
TW, TH, CW, CH = 128, 64, 167, 95


def tile_bg(hour):
    tiles = [preview.terrain_tile("xggc.pcx", c, r, hour=hour) for (c, r) in [(0, 0), (1, 1), (3, 0)]]
    return preview.field(2 * TW, int(1.7 * TH) + 16, tiles)


def place(bg, path, r, c):
    _, _, _, rgb, tr = load(path)
    out = bg.copy()
    x = (out.shape[1] - CW) // 2
    y = (out.shape[0] - CH) // 2 - 4
    cell = (rgb[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW] * 255).astype(np.uint8)
    m = ~tr[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW]
    out[y:y + CH, x:x + CW][m] = cell[m]
    return out


bgs = {h: tile_bg(h) for h in HOURS}
rows, labels = [], []
for n, r, c, lab in CELLS:
    for kind in ("current", "WINTER"):
        row = []
        for h in HOURS:
            if kind == "WINTER":
                p = f"{new_dir}/{h}/{n}.PCX"
            else:
                p = f"{old1200_dir}/{n}.PCX" if h == "1200" else f"{old_dir}/{h}/{n}.PCX"
            row.append(place(bgs[h], p, r, c))
        rows.append(np.concatenate(row, 1))
        labels.append(f"{lab}\n{kind}")
    rows.append(np.full((8, rows[-1].shape[1], 3), 25, np.uint8)); labels.append(None)
body = np.concatenate(rows[:-1], 0)
left, top = 130, 22
canvas = np.full((body.shape[0] + top, body.shape[1] + left, 3), 25, np.uint8)
canvas[top:, left:] = body
im = Image.fromarray(canvas)
d = ImageDraw.Draw(im)
for i, h in enumerate(HOURS):
    d.text((left + i * 2 * TW + TW - 14, 5), f"{h[:2]}:{h[2:]}", fill=(255, 220, 120))
y = top
for rimg, lab in zip(rows[:-1], labels[:-1]):
    if lab:
        d.text((6, y + rimg.shape[0] // 2 - 12), lab, fill=(140, 200, 255) if "WINTER" in lab else (220, 220, 220))
    y += rimg.shape[0]
im.save(dest)
print(dest, im.size)
