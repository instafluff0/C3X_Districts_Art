"""Winter resources sheet for a scenario whose resources.pcx holds extra resources.

usage: resources.py <scenario_resources.pcx> <out.pcx>

<scenario_resources.pcx> is the scenario's own noon sheet, as in summer. The goal in winter is
only to blend the icons into the snow a little, not to hide them or bury them in snow.

- The 26 standard resources are replaced by the Winter icons in Art/DayNight/Winter/1200 of
  this repo. The scenario's copies must be pixel for pixel the standard Summer ones (checked).
- Every other icon gets the same change as those 26, fitted over all their pixels: lightness
  kept, colour muted to about a third and a little cooler (in Lab: a' = 0.38 a - 0.07 b + 0.9,
  b' = -0.09 a + 0.42 b - 2.2). STRENGTH (default 1) scales it while tuning.

Transparency and the cell borders (index 254, in the sheet's own colour) don't change.
"""
import os
import sys

import numpy as np
from PIL import Image

import paths
from civ3pcx import quantize_sheet, save_pcx, validate
from land_texture import to_lab, to_rgb

STRENGTH = float(os.environ.get("STRENGTH", 1.0))
GRADE = np.array([[0.380, -0.089], [-0.071, 0.423]])   # [a, b] @ GRADE + OFFSET
OFFSET = np.array([0.91, -2.153])
CELL = 50


def load_rgb(path):
    im = Image.open(path)
    idx = np.array(im)
    pal = np.array(im.getpalette()[:768], np.uint8).reshape(-1, 3)
    return idx, pal, pal[idx]


def winter_grade(rgb):
    lab = to_lab(rgb)
    ab = lab[..., 1:] @ GRADE + OFFSET
    lab[..., 1:] = lab[..., 1:] + STRENGTH * (ab - lab[..., 1:])
    return to_rgb(lab)


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, out = sys.argv[1:]
    idx, pal, rgb = load_rgb(src)
    s_idx, _, s_rgb = load_rgb(os.path.join(paths.ART, "DayNight", "Summer", "1200", "resources.pcx"))
    w_idx, _, w_rgb = load_rgb(os.path.join(paths.ART, "DayNight", "Winter", "1200", "resources.pcx"))
    assert np.array_equal(s_idx >= 254, w_idx >= 254)

    res = winter_grade(rgb)
    standard, extra = [], []
    for r in range(idx.shape[0] // CELL):
        for c in range(idx.shape[1] // CELL):
            ys, xs = slice(r * CELL, (r + 1) * CELL), slice(c * CELL, (c + 1) * CELL)
            if not (idx[ys, xs] < 254).any():
                continue
            fits = ys.stop <= s_idx.shape[0] and xs.stop <= s_idx.shape[1] and (s_idx[ys, xs] < 254).any()
            if fits:
                same = np.array_equal(idx[ys, xs] < 254, s_idx[ys, xs] < 254) and \
                    np.array_equal(rgb[ys, xs][idx[ys, xs] < 254], s_rgb[ys, xs][s_idx[ys, xs] < 254])
                if not same:
                    raise SystemExit(f"cell row {r} col {c} is not the standard Summer icon")
                res[ys, xs] = w_rgb[ys, xs]
                standard.append((r, c))
            else:
                extra.append((r, c))

    trans = idx >= 254
    q, qpal = quantize_sheet(res, trans)
    q[idx == 254] = 254                                  # cell borders stay as they were,
    qpal[254] = pal[254]                                 # in the sheet's own colour, not #00FF00,
    save_pcx(out, q, qpal, src)                          # so the hours' green removal skips them
    probs = [p for p in validate(out, trans) if not p.startswith("pal[254]")]
    assert not probs, probs
    err = np.abs(qpal[q][~trans].astype(int) - res[~trans].astype(int)).mean()
    print(f"{out}: {len(standard)} standard icons from Winter, {len(extra)} extras graded; "
          f"mean quantization error {err:.2f}")


if __name__ == "__main__":
    main()
