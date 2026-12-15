"""Bring the natural wonders' snowy trees in line with the Winter terrain's forests and jungle.

usage: nw_pines.py <NaturalWonders.pcx> <out_dir> ["Moraine Lake" ...]     (default: Moraine Lake)

The Winter NaturalWonders sheet was painted apart from the Winter terrain, and some wonders shade
the snow on their trees a stronger blue than the terrain's. At noon that reads as cold shade. But
the golden dawn keeps blue-leaning colours blue, so that water and snow shade don't turn green or
lemon. At 0700 those trees stay blue while everything around them turns warm.

Each named wonder is matched to the terrain it stands among: the jungle wonders (JUNGLE, whose
C3X terrain is jungle) to the jungle (the first four rows of `grassland forests.pcx`), the others
to the pine forests (its last two rows). This pulls the wonder's cool pixels toward that terrain,
brightness by brightness. The target for a pixel at luma L is the terrain's mean colour at L,
moved to luma L. A pixel more than the wonder's tolerance (RGB distance; 10 unless TOLERANCE_FOR
says otherwise) from its target moves toward it until it is that far away, which removes extra
blue and the violet cast both. Pixels within that distance don't change, and every pixel keeps
its luma, so the drawing stays. Lake water, warm rock and purple index-38 pixels are left alone.
The sheet keeps its palette: new colours snap to the nearest colour it already uses, so the other
wonders are untouched.

Writes <out_dir>/NaturalWonders.pcx and <out_dir>/_preview/NaturalWonders_pines.png.
"""
import os
import sys

import numpy as np
from PIL import Image

import paths
from civ3pcx import save_pcx, validate
from wlib import smoothstep

CW, CH = 128, 88
WONDERS = ["Angel Falls", "Yosemite", "Mount Fuji", "Yellowstone", "Mount Everest", "Zhangjiajie",
           "Kilimanjaro", "Great Barrier Reef", "Matterhorn", "Moraine Lake", "Tropical Rainforest",
           "Wadi Rum", "Eyjafjallajokull", "Ha Long Bay", "Lofoten Skerries", "Geirangerfjord",
           "Delicate Arch", "Savanna"]            # C3X's default.districts_natural_wonders_config order
REF = os.path.join(paths.ART, "DayNight", "Winter", "1200", "grassland forests.pcx")
REF_ROWS = {"pines": slice(8 * CH, 10 * CH),       # the pine forests
            "jungle": slice(0, 4 * CH)}            # large and small jungle
JUNGLE = {"Tropical Rainforest", "Zhangjiajie"}    # terrain_type = jungle in C3X's config
LUMA = np.array([0.2126, 0.7152, 0.0722])
EDGES = np.arange(0, 257, 16, dtype=float)
CENTRES = (EDGES[:-1] + EDGES[1:]) / 2
TOLERANCE = float(os.environ.get("NW_TOLERANCE", 10))   # colour distance allowed from the terrain
TOLERANCE_FOR = {"Tropical Rainforest": 0.0,       # all the way: its whole canopy is snow on jungle
                 "Zhangjiajie": 4.0}


def sheet(path):
    im = Image.open(path)
    return np.array(im), np.array(im.getpalette()[:768], np.uint8).reshape(-1, 3)


def magenta(rgb):                                 # the edge stripe, index 38 = (155, 56, 213)
    return rgb[:, 1] < np.minimum(rgb[:, 0], rgb[:, 2]) - 40


def water(rgb):
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    return (g > r + 40) & (b > r + 40) & (np.abs(g - b) < 45)


def ramp(rgb, weight):
    """Weighted mean colour per luma bin, at each bin centre (empty bins interpolated)."""
    L = (rgb * LUMA).sum(1)
    out = np.zeros((len(CENTRES), 3))
    ok = np.zeros(len(CENTRES), bool)
    for i in range(len(CENTRES)):
        s = (L >= EDGES[i]) & (L < EDGES[i + 1])
        if weight[s].sum() >= 8:
            out[i] = (rgb[s] * weight[s, None]).sum(0) / weight[s].sum()
            ok[i] = True
    for ch in range(3):
        out[:, ch] = np.interp(CENTRES, CENTRES[ok], out[ok, ch])
    return out


def at(rmp, L):
    return np.stack([np.interp(L, CENTRES, rmp[:, ch]) for ch in range(3)], 1)


def recolour(idx, pal, names):
    ref_idx, ref_pal = sheet(REF)
    refs = {}
    for kind, rows in REF_ROWS.items():
        r = ref_idx[rows]
        ref_rgb = ref_pal[r[r < 254]].astype(float)
        ref_rgb = ref_rgb[~magenta(ref_rgb)]
        refs[kind] = (ramp(ref_rgb, np.ones(len(ref_rgb))), float(np.mean(ref_rgb[:, 2] - ref_rgb[:, 0])))

    usable = np.setdiff1d(np.unique(idx[idx < 254]), [i for i in range(254) if magenta(pal[i:i + 1].astype(float))[0]])
    cand = pal[usable].astype(float)
    wv = np.sqrt([0.30, 0.59, 0.11])
    out = idx.copy()
    report = []
    for name in names:
        kind = "jungle" if name in JUNGLE else "pines"
        ref, ref_br = refs[kind]
        tol = TOLERANCE_FOR.get(name, TOLERANCE)
        row, col = divmod(WONDERS.index(name), 4)
        sl = (slice(row * CH, (row + 1) * CH), slice(col * CW, (col + 1) * CW))
        cell = idx[sl]
        op = cell < 254
        rgb = pal[cell[op]].astype(float)
        keep = water(rgb) | magenta(rgb)
        L = (rgb * LUMA).sum(1)
        target = at(ref, L)
        target += (L - (target * LUMA).sum(1))[:, None]                     # at the pixel's own luma
        off = np.linalg.norm(rgb - target, axis=1)                          # same luma: a colour difference
        w = np.where(off > tol, 1 - tol / np.maximum(off, 1e-6), 0.0) * ~keep
        w *= smoothstep(-4.0, 8.0, rgb[:, 2] - rgb[:, 0])                   # never warm rock
        new = np.clip(rgb + w[:, None] * (target - rgb), 0, 255)
        uniq, inv = np.unique(np.round(new).astype(int), axis=0, return_inverse=True)
        d = (((uniq[:, None, :] - cand[None, :, :]) * wv) ** 2).sum(2)
        snapped = usable[d.argmin(1)][inv.ravel()]
        changed = w > 0.01
        new_cell = cell.copy()
        sub = new_cell[op]
        sub[changed] = snapped[changed]
        new_cell[op] = sub
        out[sl] = new_cell
        err = np.abs(pal[snapped].astype(float) - new)[changed].mean()
        br = lambda a: float(np.mean((a[:, 2] - a[:, 0])[~keep]))
        report.append(f"{name}: {int(changed.sum())} pixels, blue minus red {br(rgb):+.1f} -> "
                      f"{br(pal[sub].astype(float)):+.1f} (terrain {kind} {ref_br:+.1f}, tolerance {tol:g}), "
                      f"snap error {err:.1f}")
    return out, report


def preview(idx0, idx1, pal, names, path, scale=3):
    tiles = []
    for name in names:
        row, col = divmod(WONDERS.index(name), 4)
        sl = (slice(row * CH, (row + 1) * CH), slice(col * CW, (col + 1) * CW))
        for x in (idx0, idx1):
            c = x[sl]
            rgb = pal[c].copy()
            rgb[c >= 254] = (40, 40, 40)
            tiles.append(Image.fromarray(rgb).resize((CW * scale, CH * scale), Image.NEAREST))
    out = Image.new("RGB", (2 * CW * scale + 8, len(names) * (CH * scale + 8)), (20, 20, 20))
    for i, t in enumerate(tiles):
        out.paste(t, ((i % 2) * (CW * scale + 8), (i // 2) * (CH * scale + 8)))
    out.save(path)


def main(argv):
    src, out_dir = argv[1], paths.safe_out(argv[2])
    names = argv[3:] or ["Moraine Lake"]
    for n in names:
        if n not in WONDERS:
            sys.exit(f"unknown wonder {n!r}; one of: {', '.join(WONDERS)}")
    idx, pal = sheet(src)
    new, report = recolour(idx, pal, names)
    os.makedirs(os.path.join(out_dir, "_preview"), exist_ok=True)
    dst = os.path.join(out_dir, "NaturalWonders.pcx")
    save_pcx(dst, new, pal, src)
    probs = validate(dst, idx >= 254)
    chk = np.array(Image.open(dst))
    if not np.array_equal(chk >= 254, idx >= 254) or not np.array_equal(chk == 254, idx == 254):
        probs.append("transparency changed")
    outside = np.ones(idx.shape, bool)
    for n in names:
        row, col = divmod(WONDERS.index(n), 4)
        outside[row * CH:(row + 1) * CH, col * CW:(col + 1) * CW] = False
    if not np.array_equal(chk[outside], idx[outside]):
        probs.append("pixels outside the named wonders changed")
    for line in report:
        print(line)
    print(f"{dst}: {'OK' if not probs else 'BAD'} {probs}")
    preview(idx, chk, pal, names, os.path.join(out_dir, "_preview", "NaturalWonders_pines.png"))
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
