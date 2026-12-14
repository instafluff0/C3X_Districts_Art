"""Crop and label the 96 frames, and put them together as a gif with gifski.

usage: assemble.py <x> <y> <w> <h> <out.gif> [quality 1-100, default 95] [fps, default 8]

The loop starts at Summer noon and runs through Fall, Winter and Spring back to Summer; the
season changes at midnight. Each frame gets its season and hour, in the game's font when
$CIV3_GAME/LSANS.TTF is there.
"""
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("GIF_WORK", os.path.join(HERE, "..", "build", "cycle_gif"))
SEASONS = ["summer", "fall", "winter", "spring"]


def order():
    seq = [(s, h) for s in SEASONS for h in range(24)]
    start = seq.index(("summer", 12))
    return seq[start:] + seq[:start]


def main(argv):
    x, y, w, h = map(int, argv[1:5])
    out = argv[5]
    quality = argv[6] if len(argv) > 6 else "95"
    fps = argv[7] if len(argv) > 7 else "8"
    gifski = shutil.which("gifski") or "/opt/homebrew/bin/gifski"
    font_file = os.path.join(os.environ.get("CIV3_GAME", ""), "LSANS.TTF")
    font = ImageFont.truetype(font_file, 15) if os.path.exists(font_file) else ImageFont.load_default()
    crops = os.path.join(WORK, "crop")
    shutil.rmtree(crops, ignore_errors=True)
    os.makedirs(crops)
    names = []
    for i, (s, hr) in enumerate(order()):
        im = Image.open(os.path.join(WORK, "frames", f"{s}_{hr:02d}.ppm")).convert("RGB")
        im = im.crop((x, y, x + w, y + h))
        d = ImageDraw.Draw(im)
        label = f"{s.capitalize()}  {hr:02d}:00"
        bx, by = 8, h - 28
        d.rounded_rectangle((bx, by, bx + d.textlength(label, font=font) + 16, by + 21), radius=4, fill=(24, 20, 14))
        d.text((bx + 8, by + 2), label, font=font, fill=(236, 226, 196))
        names.append(os.path.join(crops, f"{i:03d}.png"))
        im.save(names[-1])
    subprocess.run([gifski, "-q", "--fps", fps, "--quality", quality, "-o", out] + names, check=True)
    print(f"{out}: {os.path.getsize(out) / 1e6:.1f} MB")


if __name__ == "__main__":
    if len(sys.argv) < 6:
        sys.exit(__doc__)
    main(sys.argv)
