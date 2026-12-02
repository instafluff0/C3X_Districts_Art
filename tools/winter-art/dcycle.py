"""District day-cycle strip: shipped vs WINTER across the day, each on that hour's terrain.

usage: dcycle.py <staged_season_dir> <dest.png> name[:row:col] ...
  Without :row:col the cell with the most light-key pixels in the annotation is used.
"""
import os, sys, glob
import numpy as np
from PIL import Image, ImageDraw
from wlib import load
import preview
from civ3pcx import LIGHT_KEYS
from dpreview import geom, cur_path, TW, TH
from dannot import ann_path, rgb_of

HOURS = ["0300", "0600", "0800", "1200", "1700", "1900", "2100", "2300"]
stage, dest = sys.argv[1], sys.argv[2]
specs = sys.argv[3:]


def best_cell(name, shape):
    cw, ch = geom(name, shape)
    a = ann_path(name)
    if a is None:
        return 0, 0
    _, rgb = rgb_of(a)
    key = np.zeros(rgb.shape[:2], bool)
    for c in LIGHT_KEYS: key |= np.all(rgb == np.array(c, np.uint8), -1)
    cnt = key[:shape[0] // ch * ch, :shape[1] // cw * cw].reshape(shape[0] // ch, ch, shape[1] // cw, cw).sum((1, 3))
    r, c = np.unravel_index(np.argmax(cnt), cnt.shape)
    return int(r), int(c)


def tile_bg(hour, cw, ch):
    tiles = [preview.terrain_tile("xggc.pcx", c, r, hour=hour) for (c, r) in [(0, 0), (1, 1), (3, 0), (4, 2)]]
    W, H = cw + 32, ch + 20
    bg = preview.field(W, H, tiles[1:])
    ox, oy = (cw - TW) // 2 + 16, ch - TH - ((ch - TH) // 2 if cw == 176 else 0) + 10
    t, tm = tiles[0]
    bg[oy:oy + TH, ox:ox + TW][tm] = t[tm]
    return bg


def place(bg, path, name, r, c):
    _, _, _, rgb, tr = load(path)
    cw, ch = geom(name, tr.shape)
    out = bg.copy()
    cell = (rgb[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] * 255).astype(np.uint8)
    m = ~tr[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
    out[10:10 + ch, 16:16 + cw][m] = cell[m]
    return out


def npath(name, hour):
    return [p for p in glob.glob(f"{stage}/{hour}/*") if os.path.splitext(os.path.basename(p))[0] == name][0]


blocks, labels = [], []
for s in specs:
    parts = s.split(":")
    name = parts[0]
    shape = load(cur_path(name, "1200"))[4].shape
    r, c = (int(parts[1]), int(parts[2])) if len(parts) == 3 else best_cell(name, shape)
    cw, ch = geom(name, shape)
    bgs = {h: tile_bg(h, cw, ch) for h in HOURS}
    for kind in ("current", "WINTER"):
        row = [place(bgs[h], cur_path(name, h) if kind == "current" else npath(name, h), name, r, c) for h in HOURS]
        blocks.append(np.concatenate(row, 1)); labels.append(f"{name}\n[{r},{c}]\n{kind}")
    blocks.append(None); labels.append(None)
W = max(b.shape[1] for b in blocks if b is not None)
rows = []
for b in blocks:
    if b is None:
        rows.append(np.full((6, W, 3), 25, np.uint8)); continue
    rows.append(np.concatenate([b, np.full((b.shape[0], W - b.shape[1], 3), 25, np.uint8)], 1))
body = np.concatenate(rows, 0)
left, top = 150, 20
canvas = np.full((body.shape[0] + top, body.shape[1] + left, 3), 25, np.uint8)
canvas[top:, left:] = body
im = Image.fromarray(canvas)
d = ImageDraw.Draw(im)
y = top
colw = (blocks[0].shape[1]) // len(HOURS)
for i, h in enumerate(HOURS):
    d.text((left + i * colw + colw // 2 - 14, 5), f"{h[:2]}:{h[2:]}", fill=(255, 220, 120))
for b, lab in zip(blocks, labels):
    hgt = 6 if b is None else b.shape[0]
    if lab:
        d.text((6, y + hgt // 2 - 18), lab, fill=(140, 200, 255) if "WINTER" in lab else (220, 220, 220))
    y += hgt
im = im.resize((im.width * 2, im.height * 2), Image.NEAREST) if os.environ.get("SCALE", "1") == "2" else im
im.save(dest)
print(dest, im.size)
