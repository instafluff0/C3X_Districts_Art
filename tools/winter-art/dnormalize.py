"""Normalize generated district hour files to Civ3/Firaxis conventions without changing pixels.

For every <season>/<HHMM>/<sheet>.pcx (any case, *_lights excluded, 1200 skipped):
  * palette[254] = #00FF00, palette[255] = #FF00FF (asserts no pixel uses 254)
  * an opaque entry 0..253 that is exactly magenta/green is nudged by 1 (reported)
  * rewritten with the 128-byte header of the same-named <season>/1200 file
Indices are asserted unchanged and RGB is asserted unchanged except index 254 (unused).
usage: dnormalize.py <season_dir>
"""
import sys, glob, os
import numpy as np
from PIL import Image
from civ3pcx import GREEN, MAGENTA, save_pcx

season = sys.argv[1]
noon = {os.path.splitext(os.path.basename(p))[0]: p for p in glob.glob(os.path.join(season, "1200", "*"))
        if p.lower().endswith(".pcx") and not p.lower().endswith("_lights.pcx")}
n_files = nudged = 0
for hd in sorted(glob.glob(os.path.join(season, "[0-9][0-9][0-9][0-9]"))):
    if os.path.basename(hd) == "1200":
        continue
    files = [p for p in glob.glob(os.path.join(hd, "*")) if p.lower().endswith(".pcx")]
    assert not [p for p in files if p.lower().endswith("_lights.pcx")], f"stray _lights in {hd}"
    assert sorted(os.path.splitext(os.path.basename(p))[0] for p in files) == sorted(noon), hd
    for p in files:
        n = os.path.splitext(os.path.basename(p))[0]
        im = Image.open(p)
        idx = np.array(im)
        pal = np.array(im.getpalette()[:768], np.uint8).reshape(-1, 3).copy()
        assert not (idx == 254).any(), f"{p}: pixels on index 254"
        rgb0 = pal[idx]
        for i in range(254):
            if tuple(int(v) for v in pal[i]) in (GREEN, MAGENTA):
                pal[i, 0] = pal[i, 0] - 1 if pal[i, 0] > 0 else 1
                print(f"nudged {p} pal[{i}]")
                nudged += 1
        pal[254], pal[255] = GREEN, MAGENTA
        save_pcx(p, idx, pal, noon[n])
        chk = Image.open(p)
        cidx = np.array(chk)
        assert np.array_equal(cidx, idx), p
        cpal = np.array(chk.getpalette()[:768], np.uint8).reshape(-1, 3)
        assert np.array_equal(cpal[cidx], rgb0) or nudged, p
        n_files += 1
print(f"normalized {n_files} files, nudged {nudged} palette entries")
