#!/usr/bin/env python3
"""Build the Winter/1200 TerrainBuildings.PCX (forts, camps, the mine, barricades) into an output
folder (never touches the game tree).

usage: terrain.py <out_dir>        (also writes <out_dir>/_preview/TerrainBuildings.png)

Source: Art/DayNight/Summer/1200/TerrainBuildings.PCX, which is the untouched Conquests original
(Summer never gets snow, so no stock install is needed). 4 columns x 4 rows of 128x64 cells, as
C3X slices it:
  column 0  fortress, one per era        column 2  barbarian camp, mine, (empty), barbed wire
  column 1  camp (colony), one per era   column 3  barricade, one per era
Each cell is snowed on its own, so it can have its own settings (CELLS); the sheet gets one
palette. Transparency: index 254 (#00FF00) outside the tile diamond, 255 (#FF00FF) inside; both
masks are kept exactly.
"""
import os
import sys
import numpy as np
from PIL import Image
from wlib import load, hsv, luma, smoothstep
from winterize import winterize, params_for, ERA
from civ3pcx import quantize_sheet, save_pcx, validate
import paths

NAME = "TerrainBuildings.PCX"
SRC = os.path.join(paths.ART, "DayNight", "Summer", "1200", NAME)
CW, CH = 128, 64

# Column 2 is not an era column: one middle-of-the-road profile.
NON_ERA = dict(warm_cov=0.55, neutral_cov=0.22, flat_cov=0.55)
# Green paint and camouflage are not grass: no ground snow (roof rules and edge caps still apply).
NO_GRASS = dict(veg_s0=2.0)
# Moats are recoloured like the Winter terrain water, as the canals are.
MOAT = dict(water=1.0)
# Barbed wire: thin or light-grey pixels get frost only, and are darkened (x wire_dark) so they
# still read on snow. Tank traps are green paint, so NO_GRASS keeps them from turning white.
WIRE = dict(NO_GRASS, thin_guard=1.0, wire_dark=0.6)
# The modern bunker's green dome: snow settles on its lit top, the sides keep their colour.
DOME = dict(NO_GRASS, neutral_L_lo=0.35, neutral_L_hi=0.65, neutral_cov=0.15, flat_cov=0.45)

# (column, row) -> overrides
CELLS = {
    (1, 3): dict(keep_yellow=(52, 2, 84, 42)),                      # modern camp: keep the crane yellow
    (0, 3): DOME,                                                    # modern bunker
    (3, 1): MOAT,                                                    # castle with a moat
    (3, 2): MOAT,                                                    # star fort with a moat
    (3, 3): dict(DOME, **WIRE),                                      # bunker, barbed wire, tank traps
    (2, 3): WIRE,                                                    # barbed-wire ring (unused by C3X)
}


def cell_params(col, row):
    over = dict(ERA[row] if col != 2 else NON_ERA, **CELLS.get((col, row), {}))
    return params_for(NAME, dict(over, row_h=CH, era_rows=False))


def winterize_sheet(rgb, trans):
    out = rgb.copy()
    rows, cols = trans.shape[0] // CH, trans.shape[1] // CW
    for row in range(rows):
        for col in range(cols):
            sl = (slice(row * CH, (row + 1) * CH), slice(col * CW, (col + 1) * CW))
            if trans[sl].all():
                continue
            P = cell_params(col, row)
            dark = P.pop("wire_dark", None)
            box = P.pop("keep_yellow", None)
            hue, sat, _ = hsv(rgb[sl])
            L = luma(rgb[sl])
            if dark is not None:
                wire = (1 - smoothstep(0.10, 0.20, sat)) * smoothstep(0.35, 0.50, L)
                P["nosnow"] = 0.85 * wire
            if box is not None:  # painted yellow inside the box (x0, y0, x1, y1): a dusting only
                x0, y0, x1, y1 = box
                inbox = np.zeros(L.shape, bool)
                inbox[y0:y1, x0:x1] = True
                P["nosnow"] = 0.85 * (inbox & (hue > 38) & (hue < 66) & (sat > 0.45) & (L > 0.30))
            o, d = winterize(rgb[sl], trans[sl], P)
            if dark is not None:
                w = np.maximum(np.clip(d["thin"], 0, 1), wire)
                o = o * (1.0 - (1.0 - dark) * w)[..., None]
            out[sl] = np.where(trans[sl][..., None], rgb[sl], o)
    return out


def preview(src_rgb, src_trans, dst, out_png):
    """Stock above, winter below, every cell on a snowy Winter grassland tile."""
    t = Image.open(os.path.join(paths.ART, "DayNight", "Winter", "1200", "xpgc.pcx"))
    ti = np.array(t)
    tp = np.array(t.getpalette()[:768], np.uint8).reshape(-1, 3)
    tile, tmask = tp[ti[256:320, 512:640]], ti[256:320, 512:640] < 254

    def compose(rgb8, tr):
        canvas = np.full(rgb8.shape, 24, np.uint8)
        for r in range(tr.shape[0] // CH):
            for c in range(tr.shape[1] // CW):
                sl = (slice(r * CH, (r + 1) * CH), slice(c * CW, (c + 1) * CW))
                canvas[sl][tmask] = tile[tmask]
                canvas[sl][~tr[sl]] = rgb8[sl][~tr[sl]]
        return canvas

    _, _, _, nrgb, ntr = load(dst)
    a = compose((src_rgb * 255).astype(np.uint8), src_trans)
    b = compose((nrgb * 255).astype(np.uint8), ntr)
    img = np.concatenate([a, np.full((8, a.shape[1], 3), 60, np.uint8), b], 0)
    Image.fromarray(img).resize((img.shape[1] * 2, img.shape[0] * 2), Image.NEAREST).save(out_png)


def build(out_dir):
    im, idx0, pal0, rgb, trans = load(SRC)
    out = winterize_sheet(rgb, trans)
    u8 = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
    idx, pal = quantize_sheet(u8, trans)
    idx[trans & (idx0 == 254)] = 254          # keep the green outside-diamond mask exactly
    dst = os.path.join(out_dir, NAME)
    save_pcx(dst, idx, pal, SRC)
    probs = validate(dst, trans)
    chk = np.array(Image.open(dst))
    if not np.array_equal(chk == 254, idx0 == 254): probs.append("index-254 mask differs")
    if not np.array_equal(chk == 255, trans & (idx0 != 254)): probs.append("index-255 mask differs")
    q = pal[idx][~trans].astype(int)
    e = np.abs(q - u8[~trans].astype(int)).mean()
    print(f"{NAME:30s} {'OK ' if not probs else 'BAD'} colors={len(np.unique(idx[~trans])):3d} "
          f"qerr={e:.2f} {probs}", flush=True)
    os.makedirs(os.path.join(out_dir, "_preview"), exist_ok=True)
    preview(rgb, trans, dst, os.path.join(out_dir, "_preview", "TerrainBuildings.png"))
    return dst, probs


if __name__ == "__main__":
    out_dir = paths.safe_out(sys.argv[1])
    os.makedirs(out_dir, exist_ok=True)
    _, probs = build(out_dir)
    sys.exit(1 if probs else 0)
