"""Clean the pink and green fringes off the Winter natural wonders' outlines.

usage: nw_fringe.py <NaturalWonders.pcx> <out_dir>

The Winter wonders were painted with soft edges over a magenta or green background, and the
conversion to an indexed PCX kept the blend: along many outlines, pixels are part art and part
#FF00FF or #00FF00. On a snowy map they show as purplish-pink and green dots. Inside the wonders
under 1% of pixels lean that pink, against 11% of outline pixels; Summer's sheet has none.

A fringe pixel is an opaque pixel at most 2 px from transparency that is pinker (min(R,B) - G)
or greener (G - max(R,B)) than the art next to it, by more than PINK or GREEN. The art next to
it is the median of the clean opaque pixels in the 5x5 square around it (7x7 if that has fewer
than 3). Each fringe pixel is un-mixed: as a sum a*N + b*K of that neighbour colour N and the key
colour K, by least squares, it becomes N's colour at the brightness a / (1 - b) gives it, so a
dark outline stays dark. Transparency doesn't change.

The palette keeps every colour the clean pixels use. New colours snap to the nearest of those
when one is within SNAP; the rest share the palette slots only the fringe used (k-means), so
the other pixels of the sheet are untouched.

Writes <out_dir>/NaturalWonders.pcx and <out_dir>/_preview/NaturalWonders_fringe.png.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy.cluster.vq import kmeans2
from scipy.ndimage import distance_transform_edt

import paths
from civ3pcx import FORBIDDEN, save_pcx, validate

PINK = float(os.environ.get("PINK", 15))
GREEN = float(os.environ.get("GREEN", 8))
SNAP = float(os.environ.get("SNAP", 6))
KEYS = {"pink": np.array((255.0, 0.0, 255.0)), "green": np.array((0.0, 255.0, 0.0))}
CW, CH = 128, 88


def scores(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return np.minimum(r, b) - g, g - np.maximum(r, b)


def find_fringe(rgb, op):
    dist = distance_transform_edt(op)
    pink, green = scores(rgb)
    near = op & (dist <= 2)
    suspect = near & ((pink > PINK) | (green > GREEN))
    clean = op & ~suspect
    H, W = op.shape
    fringe, key, nbr = np.zeros((H, W), bool), np.zeros((H, W), object), np.zeros((H, W, 3))
    for y, x in zip(*np.nonzero(suspect)):
        for rad in (2, 3):
            y0, y1, x0, x1 = max(0, y - rad), min(H, y + rad + 1), max(0, x - rad), min(W, x + rad + 1)
            m = clean[y0:y1, x0:x1]
            if m.sum() >= 3:
                break
        if m.sum() == 0:
            continue
        n = np.median(rgb[y0:y1, x0:x1][m], 0)
        np_, ng = scores(n[None])
        p, gr = pink[y, x], green[y, x]
        if p - np_[0] > PINK:
            k = "pink"
        elif gr - ng[0] > GREEN:
            k = "green"
        else:
            continue
        fringe[y, x], key[y, x], nbr[y, x] = True, k, n
    return fringe, key, nbr


def unmix(p, n, k):
    """p = a*n + b*k by least squares (a, b >= 0); the art colour is n * a / (1 - b)."""
    A = np.stack([n, k], 1)
    (a, b), *_ = np.linalg.lstsq(A, p, rcond=None)
    a, b = max(a, 0.0), min(max(b, 0.0), 0.9)
    if a == 0:
        return n
    return np.clip(n * a / (1 - b), 0, 255)


def repaint(idx, pal, rgb, fringe, key, nbr):
    new = rgb.copy()
    for y, x in zip(*np.nonzero(fringe)):
        new[y, x] = unmix(rgb[y, x], nbr[y, x], KEYS[key[y, x]])
    out = idx.copy()
    keep = np.unique(idx[(idx < 254) & ~fringe])
    free = [i for i in range(254) if i not in set(keep.tolist())]
    want = new[fringe]
    kp = pal[keep].astype(float)
    d = np.sqrt(((want[:, None, :] - kp[None]) ** 2).sum(-1))
    near = d.min(1) <= SNAP
    choice = keep[d.argmin(1)]
    pal = pal.copy()
    rest = want[~near]
    if len(rest):
        if len(free) == 0:
            raise SystemExit("no free palette slots for the repainted fringe")
        k = min(len(free), len(np.unique(rest.round(), axis=0)))
        cent, lab = kmeans2(rest, k, seed=1, minit="++")
        cent = np.clip(np.round(cent), 0, 255).astype(np.uint8)
        for j, c in enumerate(cent):
            while tuple(int(v) for v in c) in FORBIDDEN:
                c = c.copy(); c[1] = min(255, c[1] + 1)
            pal[free[j]] = c
        choice[~near] = np.array(free)[lab]
    out[fringe] = choice
    err = np.abs(pal[out[fringe]].astype(float) - want).mean()
    return out, pal, new, err


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, out_dir = sys.argv[1], paths.safe_out(sys.argv[2])
    im = Image.open(src)
    idx = np.array(im)
    pal = np.array(im.getpalette()[:768], np.uint8).reshape(-1, 3)
    rgb = pal[idx].astype(float)
    op = idx < 254
    fringe, key, nbr = find_fringe(rgb, op)
    out, pal2, new, err = repaint(idx, pal, rgb, fringe, key, nbr)
    os.makedirs(os.path.join(out_dir, "_preview"), exist_ok=True)
    dst = os.path.join(out_dir, "NaturalWonders.pcx")
    save_pcx(dst, out, pal2, src)
    probs = validate(dst, idx >= 254)
    assert not probs, probs
    chk = np.array(Image.open(dst))
    assert np.array_equal(chk == 254, idx == 254) and np.array_equal(chk == 255, idx == 255)
    npink = int(sum(1 for v in key[fringe] if v == "pink"))
    print(f"{dst}: {npink} pink and {int(fringe.sum()) - npink} green fringe pixels repainted, "
          f"mean snap error {err:.1f}; other pixels unchanged: {np.array_equal(pal2[out][~fringe], pal[idx][~fringe])}")
    per = np.zeros((idx.shape[0] // CH, idx.shape[1] // CW), int)
    ys, xs = np.nonzero(fringe)
    np.add.at(per, (ys // CH, xs // CW), 1)
    print("per wonder cell:\n", per)
    # preview: before above, after below, on a light grey
    bg = np.array((222, 230, 242), np.uint8)
    a = np.where(op[..., None], pal[idx], bg)
    b = np.where(op[..., None], pal2[out], bg)
    img = np.concatenate([a, np.full((6, a.shape[1], 3), 40, np.uint8), b], 0)
    Image.fromarray(img).resize((img.shape[1] * 2, img.shape[0] * 2), Image.NEAREST).save(
        os.path.join(out_dir, "_preview", "NaturalWonders_fringe.png"))


if __name__ == "__main__":
    main()
