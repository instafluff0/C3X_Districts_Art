"""Find what moves on screen, to choose a crop that stays still.

usage: animated.py <shot.ppm> <shot.ppm> [<shot.ppm> ...]

Give it shots of the same hour and season taken at different moments (shot.sh's last argument).
Units play their idle animations on the game's real clock, so anything that differs between the
shots is animated. Prints a box around each animated area and writes, next to the first shot,
<name>_animated.npy (the mask) and <name>_animated.png (the shot with animated pixels in magenta).
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage


def main(paths):
    shots = [np.array(Image.open(p).convert("RGB")).astype(int) for p in paths]
    moving = np.zeros(shots[0].shape[:2], bool)
    for i in range(len(shots)):
        for j in range(i + 1, len(shots)):
            moving |= np.abs(shots[i] - shots[j]).sum(2) > 0
    print(f"{int(moving.sum())} animated pixels")
    labels, _ = ndimage.label(ndimage.binary_dilation(moving, iterations=3))
    for box in ndimage.find_objects(labels):
        print(f"  x {box[1].start}-{box[1].stop}, y {box[0].start}-{box[0].stop}")
    stem = os.path.splitext(paths[0])[0]
    np.save(stem + "_animated.npy", moving)
    view = shots[0].astype(np.uint8)
    view[moving] = (255, 0, 255)
    Image.fromarray(view).save(stem + "_animated.png")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1:])
