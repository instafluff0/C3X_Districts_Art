"""Contact sheets at true game scale on Winter terrain: rows = eras, per civ: stock | new.

usage: sheets.py <new_dir> <dest_dir> [hour] [stock_dir]
  writes <dest_dir>/cities_<hour>.png and walled_<hour>.png; stock_dir defaults to the stock
  $C3X_STOCK_ART/DayNight/Winter/<hour>
"""
import sys, numpy as np
from PIL import Image, ImageDraw
from paths import DN
from wlib import load
import preview

out_dir, dest, hour = sys.argv[1], sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "1200")
src_dir = sys.argv[4] if len(sys.argv) > 4 else f"{DN}/Winter/{hour}"
TW, TH = 128, 64
CW, CH = 167, 95
tiles = [preview.terrain_tile("xggc.pcx", c, r, hour=hour) for (c, r) in [(0, 0), (1, 1), (3, 0), (4, 2), (1, 3)]]
ERAS = ["Ancient", "Medieval", "Industrial", "Modern"]


def cell_on_tile(sheet_rgb, trans, r, c):
    W, H = 2 * TW, int(1.7 * TH) + 20
    bg = preview.field(W, H, tiles)
    x = (W - CW) // 2
    y = (H - CH) // 2 - 4
    cell = sheet_rgb[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW]
    m = ~trans[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW]
    reg = bg[y:y + CH, x:x + CW]
    reg[m] = cell[m]
    return bg


def sheet(names, col, title, path):
    blocks = []
    head_h = 34
    for r in range(4):
        row = []
        for n in names:
            _, _, _, a, at = load(f"{src_dir}/{n}.PCX")
            _, _, _, b, bt = load(f"{out_dir}/{n}.PCX")
            A = cell_on_tile((a * 255).astype(np.uint8), at, r, col)
            B = cell_on_tile((b * 255).astype(np.uint8), bt, r, col)
            row += [A, B, np.full((A.shape[0], 10, 3), 25, np.uint8)]
        blocks.append(np.concatenate(row[:-1], 1))
    body = np.concatenate(blocks, 0)
    canvas = np.full((body.shape[0] + head_h, body.shape[1] + 80, 3), 25, np.uint8)
    canvas[head_h:, 80:] = body
    im = Image.fromarray(canvas)
    d = ImageDraw.Draw(im)
    pw = 2 * TW
    for i, n in enumerate(names):
        x0 = 80 + i * (2 * pw + 10)
        d.text((x0 + 6, 4), f"{n}  current", fill=(220, 220, 220))
        d.text((x0 + pw + 6, 4), f"{n}  WINTER", fill=(140, 200, 255))
    d.text((6, 4), title[:12], fill=(255, 220, 120))
    rh = blocks[0].shape[0]
    for r, e in enumerate(ERAS):
        d.text((6, head_h + r * rh + rh // 2 - 6), e, fill=(220, 220, 220))
    im.save(path)
    print(path, im.size)


col = 2  # largest city size
sheet(["rAMER", "rASIAN", "rEURO", "rMIDEAST", "rROMAN"], col, f"{hour} cities", f"{dest}/cities_{hour}.png")
sheet(["AMERWALL", "ASIANWALL", "EUROWALL", "MIDEASTWALL", "ROMANWALL"], 0, f"{hour} walled", f"{dest}/walled_{hour}.png")
