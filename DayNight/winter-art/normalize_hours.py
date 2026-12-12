"""Normalize generated hour files to the Civ3/Firaxis conventions without changing pixels.

For every <season>/<HHMM>/<name>.PCX of the city set:
  * palette[254] = #00FF00, palette[255] = #FF00FF (asserts no pixel uses 254)
  * any opaque entry 0..253 that is exactly magenta/green is nudged by 1 (reported)
  * rewritten with the 128-byte header of the season's 1200 file (dpi/screen like Firaxis)
usage: normalize_hours.py <season_dir> [--only-hour HHMM]
"""
import sys, glob, os
import numpy as np
from PIL import Image
from civ3pcx import GREEN, MAGENTA, save_pcx

FILES = ["rAMER", "rASIAN", "rEURO", "rMIDEAST", "rROMAN",
         "AMERWALL", "ASIANWALL", "EUROWALL", "MIDEASTWALL", "ROMANWALL"]

args = sys.argv[1:]
only_hour = None
if "--only-hour" in args:
    i = args.index("--only-hour")
    only_hour = args[i + 1]
    del args[i:i + 2]
season = args[0]
n_files = 0
for hd in sorted(glob.glob(os.path.join(season, "[0-9][0-9][0-9][0-9]"))):
    if os.path.basename(hd) == "1200" or (only_hour and os.path.basename(hd) != only_hour):
        continue
    for n in FILES:
        p = os.path.join(hd, f"{n}.PCX")
        im = Image.open(p)
        idx = np.array(im)
        pal = np.array(im.getpalette()[:768], np.uint8).reshape(-1, 3).copy()
        assert not (idx == 254).any(), f"{p}: pixels on index 254"
        before = pal.copy()
        for i in range(254):
            if tuple(int(v) for v in pal[i]) in (GREEN, MAGENTA):
                pal[i, 0] = pal[i, 0] - 1 if pal[i, 0] > 0 else 1
                print(f"nudged {p} pal[{i}]")
        pal[254], pal[255] = GREEN, MAGENTA
        save_pcx(p, idx, pal, os.path.join(season, "1200", f"{n}.PCX"))
        assert np.array_equal(np.array(Image.open(p)), idx), p
        n_files += 1
print(f"normalized {n_files} files")
