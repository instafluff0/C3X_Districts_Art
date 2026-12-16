#!/usr/bin/env python3
"""Build the Winter/1200 goodyhuts.pcx into an output folder (never touches the game tree).

usage: huts.py <out_dir>        (also writes <out_dir>/_preview/goodyhuts.png)

Source: Art/DayNight/Summer/1200/goodyhuts.pcx, the untouched Conquests original. 3 x 3 cells of
128x64, 8 used: tribal villages of thatched round huts on a patch of grass. Each cell is snowed
on its own with the city model and the ancient era's settings, except HUTS below; the sheet gets
one palette. A goody hut is something to find on the map, so it must stay easy to spot on snow.
The grass turns to snow as in the cities, but the thatch keeps its colour: snow lies only on the
roofs' edges and a little on their tops (an ancient city's roofs would go nearly white).
Transparency: index 254 (#00FF00) and 255 (#FF00FF) masks are kept exactly. The night lights
come from Summer's goodyhuts_lights.pcx, which still fits because no hut moves.
"""
import os
import sys

import numpy as np

import paths
from civ3pcx import quantize_sheet, save_pcx, validate
from terrain import preview
from winterize import ERA, params_for, winterize
from wlib import load

NAME = "goodyhuts.pcx"
SRC = os.path.join(paths.ART, "DayNight", "Summer", "1200", NAME)
CW, CH = 128, 64
# Snow on the thatch, on smooth flat roofs and on other pale surfaces: far less than ERA[0]'s
# 0.86 / 0.45 / 0.22. Overridable from the environment while tuning (HUT_WARM_COV=0.3 ...).
HUTS = {k: float(os.environ.get("HUT_" + k.upper(), v))
        for k, v in (("warm_cov", 0.15), ("flat_cov", 0.15), ("neutral_cov", 0.10))}


def winterize_sheet(rgb, trans):
    out = rgb.copy()
    P = params_for(NAME, dict(ERA[0], row_h=CH, era_rows=False, **HUTS))
    for row in range(trans.shape[0] // CH):
        for col in range(trans.shape[1] // CW):
            sl = (slice(row * CH, (row + 1) * CH), slice(col * CW, (col + 1) * CW))
            if trans[sl].all():
                continue
            o, _ = winterize(rgb[sl], trans[sl], dict(P))
            out[sl] = np.where(trans[sl][..., None], rgb[sl], o)
    return out


def build(out_dir):
    _, idx0, _, rgb, trans = load(SRC)
    out = winterize_sheet(rgb, trans)
    u8 = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
    idx, pal = quantize_sheet(u8, trans)
    idx[trans & (idx0 == 254)] = 254
    dst = os.path.join(out_dir, NAME)
    save_pcx(dst, idx, pal, SRC)
    probs = validate(dst, trans)
    q = pal[idx][~trans].astype(int)
    e = np.abs(q - u8[~trans].astype(int)).mean()
    print(f"{NAME} {'OK' if not probs else 'BAD'} colors={len(np.unique(idx[~trans]))} qerr={e:.2f} {probs}")
    os.makedirs(os.path.join(out_dir, "_preview"), exist_ok=True)
    preview(rgb, trans, dst, os.path.join(out_dir, "_preview", "goodyhuts.png"))
    return dst, probs


if __name__ == "__main__":
    out_dir = paths.safe_out(sys.argv[1])
    os.makedirs(out_dir, exist_ok=True)
    _, probs = build(out_dir)
    sys.exit(1 if probs else 0)
