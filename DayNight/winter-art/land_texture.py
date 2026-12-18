"""Winter plains a step more beige, faint stones on the desert, and greyer, mottled tundra.

usage: land_texture.py <painted_1200_dir> <out_dir> [sheet ...]

<painted_1200_dir> holds the Winter terrain sheets as painted, before this script (see the
README for taking them from git). With no sheet names, the 10 terrain sheets that hold plains,
desert or tundra and their 3 irrigation sheets are done. Writes <out_dir>/<sheet>.pcx.

Each pixel's land type comes from Summer's sheet of the same name (the untouched Civ3 original):
the nearest of that sheet's three pure-tile colours, cleaned with a 5x5 majority and softened with
a 1 px blur. Coast, blend shapes and transparency don't change.

- Plains keep their painted colour, only more of it: each plains pixel's difference from the
  white snow is doubled in lightness and multiplied by 2.5 on the warm side of its colour. The
  blue flecks painted into the plains keep their colour.
- Desert: its lightness drops by 1.5, and small stones poke through the snow, blended 30% over
  it, with grains of grit around them. A stone is warm grey-brown, reddish or slate, lit on top,
  dark underneath, and some have a cap of snow; each casts a blue snow shadow below and to the
  right. They gather in loose patches. Positions are random but fixed, seeded by the sheet's
  name, and only where the whole stone is inside the tile and on desert.
- Tundra: a little greyer all over (L -2.5), and more so in soft blue-grey patches (up to L -9
  and b -3.5 more). The patches are Summer tundra's own light and dark, a few to ~15 px across.
  Every open tundra square on the map is drawn with one tile, so random patches would repeat
  as the same blobs; Summer's pattern was painted to hide that, and joins up across tiles.
- Irrigation sheets get their ground's colour change on the fields only, and no stones. On the
  plains sheet, only the fields' snow: the canals' banks and shadows keep their painted colour.

The settings below can be overridden from the environment while tuning (e.g. PEBBLES=12).
"""
import os
import sys
import zlib

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, gaussian_filter, uniform_filter

import paths
from civ3pcx import quantize_sheet, save_pcx, validate


def _env(name, default):
    return float(os.environ.get(name, default))


SNOW = np.array((98.7, -0.1, -0.9))     # Lab mean of the painted desert: the white snow
PLAINS_K = _env("PLAINS_K", 2.0)        # x the plains' lightness difference from the snow
PLAINS_KC = _env("PLAINS_KC", 2.5)      # x its warm colour difference
# On the plains irrigation sheet, only the snow of the fields is plains: the canals' grey banks
# and shadows are much darker (L 63-80) than any plains pixel (L 89 and up), and doubling their
# difference from the snow turned them near-black. The change fades in between these lightnesses.
PLAINS_IRR_L0 = _env("PLAINS_IRR_L0", 80.0)
PLAINS_IRR_L1 = _env("PLAINS_IRR_L1", 90.0)
DESERT_DIM = _env("DESERT_DIM", 1.5)    # L taken off the desert
PEBBLES = _env("PEBBLES", 18)           # stones per 1,000 desert pixels
PEBBLE_L = _env("PEBBLE_L", 74)         # the stones' mean lightness
PEBBLE_ALPHA = _env("PEBBLE_ALPHA", 0.3)    # how much a stone shows over the snow
SPECKS = _env("SPECKS", 50)             # grains of grit per 1,000 desert pixels
GRIT_L = _env("GRIT_L", 4)              # how much darker a grain is (0.5 to 1.5 times this)
TUNDRA_GREY = _env("TUNDRA_GREY", 2.5)  # L taken off all of the tundra
TUNDRA_MOTTLE = _env("TUNDRA_MOTTLE", 9)    # up to this much more L off in its patches
TUNDRA_COOL = _env("TUNDRA_COOL", 3.5)  # up to this much b off in the patches: blue-grey
TUNDRA_FINE = _env("TUNDRA_FINE", 1.5)  # the patches: Summer's light and dark blurred this much (px),
TUNDRA_COARSE = _env("TUNDRA_COARSE", 10)   # less its blur by this much

# Stones, drawn small: L lit, S stone, D dark, h blue snow shadow, w snow cap, . untouched.
STONES = [s.strip("\n").split("\n") for s in ("""
.LL.
LSSD
.SDD
..hh
""", """
LS
SD
.h
""", """
LSh
""", """
.LLS.
LSSSD
.SDDD
..hhh
""", """
LLSS
SDDD
.hhh
""", """
.ww.
wSSD
.SDD
..hh
""", """
ww
SD
.h
""", """
.L.
LSD
SDD
.hh
""")]
WEIGHTS = np.array([3, 5, 6, 1, 2, 2, 3, 2], float)

TYPES = {"tgc": ("tundra", "grassland", "coast"), "pgc": ("plains", "grassland", "coast"),
         "dgc": ("desert", "grassland", "coast"), "dpc": ("desert", "plains", "coast"),
         "dgp": ("desert", "grassland", "plains")}
IRRIGATION = {"irrigation PLAINS": "plains", "irrigation DESETT": "desert",   # sic: DESETT
              "irrigation TUNDRA": "tundra"}
SUMMER = os.path.join(paths.ART, "DayNight", "Summer", "1200")

M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
WP = np.array([0.95047, 1.0, 1.08883])


def to_lab(rgb):
    c = rgb.astype(np.float64) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = np.einsum("ij,...j->...i", M, c) / WP
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def to_rgb(lab):
    fy = (lab[..., 0] + 16) / 116
    f = np.stack([fy + lab[..., 1] / 500, fy, fy - lab[..., 2] / 200], -1)
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * WP
    c = np.einsum("ij,...j->...i", np.linalg.inv(M), xyz)
    c = np.where(c > 0.0031308, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055, 12.92 * c)
    return np.clip(np.round(c * 255), 0, 255).astype(np.uint8)


def find(folder, name):
    """The file <name>.pcx in folder, whatever its case."""
    for f in os.listdir(folder):
        if f.lower() == name.lower() + ".pcx":
            return os.path.join(folder, f)
    raise SystemExit(f"{name}.pcx is not in {folder}")


def load(path):
    im = Image.open(path)
    return np.array(im), np.array(im.getpalette()[:768], np.uint8).reshape(-1, 3)


def tile(a, i):
    r, c = divmod(i, 9)
    return a[r * 64:(r + 1) * 64, c * 128:(c + 1) * 128]


def type_weights(summer_path):
    """Per-pixel weights of the sheet's three types, from the Summer original."""
    xs, ps = load(summer_path)
    op = xs < 254
    L = to_lab(ps[xs])
    cents = [tile(L, i)[tile(op, i)].mean(0) for i in (0, 40, 80)]        # the pure tiles
    k = np.argmin(np.stack([np.linalg.norm(L - c, axis=-1) for c in cents]), 0)
    votes = np.stack([uniform_filter(((k == j) & op).astype(float), 5) for j in range(3)])
    k = np.argmax(votes, 0)
    soft = np.stack([gaussian_filter(((k == j) & op).astype(float), 1.0) for j in range(3)])
    return soft / np.maximum(soft.sum(0), 1e-6), op


def plains(lab, w):
    """More of the plains' own colour: its lightness and the warm side of its colour."""
    d = lab - SNOW
    d[..., 1:] = np.maximum(d[..., 1:], 0)
    k = np.array((PLAINS_K, PLAINS_KC, PLAINS_KC)) - 1
    return lab + w[..., None] * d * k


def summer_mottle(summer_lab, op):
    """Summer tundra's own light and dark at the size of soft patches, as 0..1 (1 where Summer is
    darkest). Summer's tiles were painted to join without seams, so the patches do too."""
    L = summer_lab[..., 0]

    def blur(a, s):
        return gaussian_filter(np.where(op, a, 0), s) / np.maximum(gaussian_filter(op.astype(float), s), 1e-6)

    dev = blur(L, TUNDRA_FINE) - blur(L, TUNDRA_COARSE)
    z = -dev / max(dev[op].std(), 1e-6)
    return np.where(op, np.clip((z + 0.5) / 2.5, 0, 1), 0)


def tundra(lab, w, summer_lab, op):
    """Greyer tundra: all of it a little darker, more so in soft blue-grey patches."""
    patches = summer_mottle(summer_lab, op)
    out = lab.copy()
    out[..., 0] -= w * (TUNDRA_GREY + TUNDRA_MOTTLE * patches)
    out[..., 2] -= w * TUNDRA_COOL * patches
    return out


def desert_dim(lab, w):
    out = lab.copy()
    out[..., 0] -= w * DESERT_DIM
    return out


def pebbles(lab, w, op, seed):
    """Stones and grit on the desert, in loose patches, where the whole stone is opaque."""
    rng = np.random.default_rng(seed)
    patch = gaussian_filter(rng.normal(size=op.shape), 6)
    patch = np.clip((patch - patch.mean()) / patch.std() * 0.6 + 0.7, 0, 1.6)   # where stones gather
    inside = binary_erosion(op, np.ones((5, 7), bool))                         # room for any stone
    taken = np.zeros_like(op)
    out = lab.copy()
    cand = np.argwhere(inside & (w > 0.7))
    n = int(len(cand) * PEBBLES / 1000)
    a = PEBBLE_ALPHA
    placed = 0
    for y, x in cand[rng.permutation(len(cand))]:
        if placed >= n:
            break
        if taken[max(y - 2, 0):y + 6, max(x - 2, 0):x + 7].any() or rng.random() > w[y, x] ** 3 * patch[y, x] / 1.6:
            continue
        rows = STONES[rng.choice(len(STONES), p=WEIGHTS / WEIGHTS.sum())]
        tone = rng.choice(3, p=(0.6, 0.25, 0.15))   # grey-brown, reddish, slate
        base = np.array((PEBBLE_L + rng.normal(0, 7),
                         (2.5, 7.0, 0.5)[tone] + rng.normal(0, 1),
                         (8.0, 11.0, 1.0)[tone] + rng.normal(0, 2)))
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                yy, xx = y + dy, x + dx
                if ch == "h":
                    out[yy, xx] += a * np.array((-5.0, 0.3, -4.0))
                elif ch == "w":
                    out[yy, xx] = (1 - a) * out[yy, xx] + a * np.array((99.0, -0.3, -1.5))
                elif ch in "LSD":
                    stone = base + {"L": (13, -0.5, -1), "S": (0, 0, 0), "D": (-12, 0.5, 1)}[ch]
                    out[yy, xx] = (1 - a) * out[yy, xx] + a * stone
        taken[y, x] = True
        placed += 1
    grit = (rng.random(op.shape) < SPECKS / 1000 * patch * w ** 2) & op
    out[grit] += np.stack([-rng.uniform(0.5, 1.5, grit.sum()) * GRIT_L,
                           np.full(grit.sum(), 1.0), np.full(grit.sum(), 3.0)], -1)
    return out, placed


def write(out, src_path, xw, lab):
    op = xw < 254
    rgb = to_rgb(lab)
    idx, pal = quantize_sheet(rgb, ~op)
    idx[xw == 254] = 254                      # the few painted 254 pixels stay as they were
    dst = os.path.join(out, os.path.basename(src_path))
    save_pcx(dst, idx, pal, src_path)
    probs = validate(dst, xw >= 254)
    assert not probs, f"{dst}: {probs}"
    return np.abs(pal[idx][op].astype(int) - rgb[op].astype(int)).mean()


def do_sheet(src, out, name):
    types = TYPES[name.lstrip("l")[1:]]
    src_path = find(src, name)
    xw, pw = load(src_path)
    soft, op = type_weights(find(SUMMER, name))
    assert np.array_equal(op, xw < 254), f"{name}: transparency differs from Summer's"
    lab = to_lab(pw[xw])
    wp = sum(soft[j] for j, t in enumerate(types) if t == "plains") * op
    wd = sum(soft[j] for j, t in enumerate(types) if t == "desert") * op
    wt = sum(soft[j] for j, t in enumerate(types) if t == "tundra") * op
    note = []
    if np.any(wt):
        xs, ps = load(find(SUMMER, name))
        lab = tundra(lab, wt, to_lab(ps[xs]), op)
        note.append("tundra")
    if np.any(wp):
        lab = plains(lab, wp)
        note.append("plains")
    if np.any(wd):
        lab, n = pebbles(desert_dim(lab, wd), wd, op, zlib.crc32(name.encode()))
        note.append(f"desert with {n} stones")
    err = write(out, src_path, xw, lab)
    print(f"{name}: {', '.join(note)}; quantise error {err:.2f}/255")


def do_irrigation(src, out, name):
    ground = IRRIGATION[name]
    src_path = find(src, name)
    xs, ps = load(find(SUMMER, name))
    xw, pw = load(src_path)
    op = xw < 254
    diff = int((op != (xs < 254)).sum())
    assert diff < 50, f"{name}: transparency differs from Summer's at {diff} px"   # PLAINS: 6 px
    ls = to_lab(ps[xs])
    channel = (ls[..., 1] < -12) & (ls[..., 2] < 8)                         # cyan water
    field = gaussian_filter((~channel & op & (xs < 254)).astype(float), 0.7) * op
    lab = to_lab(pw[xw])
    if ground == "plains":
        t = np.clip((lab[..., 0] - PLAINS_IRR_L0) / (PLAINS_IRR_L1 - PLAINS_IRR_L0), 0, 1)
        field = field * t * t * (3 - 2 * t)
    lab = {"plains": lambda: plains(lab, field), "desert": lambda: desert_dim(lab, field),
           "tundra": lambda: tundra(lab, field, ls, op)}[ground]()
    err = write(out, src_path, xw, lab)
    print(f"{name}: {ground} fields; quantise error {err:.2f}/255")


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    src, out = sys.argv[1], paths.safe_out(sys.argv[2])
    names = sys.argv[3:] or [f"{p}{t}" for p in ("x", "lx") for t in TYPES] + list(IRRIGATION)
    os.makedirs(out, exist_ok=True)
    for n in names:
        (do_irrigation if n in IRRIGATION else do_sheet)(src, out, n)


if __name__ == "__main__":
    main()
