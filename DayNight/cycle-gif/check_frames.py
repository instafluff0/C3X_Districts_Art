"""Check the 96 frames before making the gif.

usage: check_frames.py <x> <y> <w> <h>       (the crop assemble.py will use)

Fails if a frame is missing, if the unit panel differs between frames (a turn ended, or another
unit got selected), or if anything inside the crop moves: hours whose art is identical (0100 and
2300, 0200 and 2200, 0300 and 2100) must match there pixel for pixel, except in Winter, whose
evening is less red than its morning (generate.sh's WINTER_EVENING). Also prints each season's
brightness by hour (noon should be the brightest) and lists frames with a lot of parchment-
coloured pixels, which might be a dialog over the map; in Winter that's usually just snow.
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("GIF_WORK", os.path.join(HERE, "..", "build", "cycle_gif"))
SEASONS = ["summer", "fall", "winter", "spring"]
PANEL = (760, 645, 995, 760)          # the unit panel, bottom right: x0, y0, x1, y1
SAME_ART = [(1, 23), (2, 22), (3, 21)]
SAME_ART_SEASONS = ["summer", "fall", "spring"]   # Winter's evening has its own warmth


def load(s, h):
    f = os.path.join(WORK, "frames", f"{s}_{h:02d}.ppm")
    return np.array(Image.open(f).convert("RGB")).astype(int) if os.path.exists(f) else None


def main(x, y, w, h):
    problems, look, panel = [], [], None
    frames = {(s, hr): load(s, hr) for s in SEASONS for hr in range(24)}
    for (s, hr), a in frames.items():
        if a is None:
            problems.append(f"{s} {hr:02d}: missing")
            continue
        p = a[PANEL[1]:PANEL[3], PANEL[0]:PANEL[2]]
        if panel is None:
            panel, parch = p, a[700, 800]
        elif not np.array_equal(p, panel):
            problems.append(f"{s} {hr:02d}: the unit panel differs")
        if (np.abs(a[60:600, 100:900] - parch).sum(2) < 18).mean() > 0.02:
            look.append(f"{s} {hr:02d}")
    for s in SAME_ART_SEASONS:
        for a, b in SAME_ART:
            fa, fb = frames[(s, a)], frames[(s, b)]
            if fa is not None and fb is not None:
                n = int((np.abs(fa[y:y + h, x:x + w] - fb[y:y + h, x:x + w]).sum(2) > 0).sum())
                if n:
                    problems.append(f"{s} {a:02d} and {b:02d}: {n} pixels differ inside the crop")
    for s in SEASONS:
        row = [(frames[(s, hr)][60:600, 100:900] * [0.2126, 0.7152, 0.0722]).sum(2).mean()
               if frames[(s, hr)] is not None else 0 for hr in range(24)]
        print(f"{s:7s}", " ".join(f"{v:3.0f}" for v in row), f" brightest {int(np.argmax(row)):02d}")
    if look:
        print("lots of parchment colour, look at these:", ", ".join(look))
    print("problems:", "; ".join(problems) if problems else "none")
    return 1 if problems else 0


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    sys.exit(main(*map(int, sys.argv[1:])))
