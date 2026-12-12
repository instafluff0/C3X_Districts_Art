"""Transplant day/night light annotations onto new Winter 1200 art.

<name>_lights.PCX = winter art + every pixel of the existing annotation whose RGB is
exactly one of the LIGHT_KEYS (that's all civ3_city_lights.py reads from it).
Key colours get dedicated palette slots; 254=#00FF00, 255=#FF00FF as usual.

usage: annot.py <winter_1200_dir> <out_dir>     (needs C3X_STOCK_ART)
"""
import os, sys, numpy as np
from scipy.spatial import cKDTree
from PIL import Image
from paths import DN, safe_out
ORIG_ANN = f"{DN}/Winter/Annotations"  # stock annotations
from civ3pcx import LIGHT_KEYS, GREEN, MAGENTA, build_palette, sanitize_palette, save_pcx

FILES = ["rAMER", "rASIAN", "rEURO", "rMIDEAST", "rROMAN",
         "AMERWALL", "ASIANWALL", "EUROWALL", "MIDEASTWALL", "ROMANWALL"]
WV = np.array([0.30, 0.59, 0.11]) ** 0.5 * 1.7


def rgb_of(path):
    im = Image.open(path)
    idx = np.array(im)
    pal = np.array(im.getpalette()[:768], np.uint8).reshape(-1, 3)
    return idx, pal[idx]


def transplant(name, winter_dir, out_dir):
    ann_path = f"{ORIG_ANN}/{name}_lights.PCX"
    a_idx, a_rgb = rgb_of(ann_path)
    w_idx, w_rgb = rgb_of(f"{winter_dir}/{name}.PCX")
    keys = np.array(LIGHT_KEYS, np.uint8)
    keymask = np.zeros(a_idx.shape, bool)
    key_id = np.full(a_idx.shape, -1)
    for k, c in enumerate(keys):
        m = np.all(a_rgb == c, -1)
        keymask |= m
        key_id[m] = k
    used = sorted(set(key_id[keymask].tolist()))
    trans = (w_idx >= 254) & ~keymask
    body = ~trans & ~keymask
    pal_body, _ = build_palette(w_rgb[body], ncol=254 - len(used))
    pal_body = sanitize_palette(pal_body)
    lab = cKDTree(pal_body.astype(float) * WV).query(w_rgb[body].astype(float) * WV)[1]
    idx = np.full(a_idx.shape, 255, np.uint8)
    idx[body] = lab
    pal = np.zeros((256, 3), np.uint8)
    pal[:len(pal_body)] = pal_body
    for j, k in enumerate(used):
        slot = len(pal_body) + j
        pal[slot] = keys[k]
        idx[key_id == k] = slot
    pal[254], pal[255] = GREEN, MAGENTA
    os.makedirs(out_dir, exist_ok=True)
    dst = f"{out_dir}/{name}_lights.PCX"
    save_pcx(dst, idx, pal, ann_path)
    # verify: key pixels round-trip exactly, nothing else matches a key
    _, chk = rgb_of(dst)
    ok_keys = all(np.array_equal(np.all(chk == c, -1), np.all(a_rgb == c, -1)) for c in keys)
    on_trans = int((keymask & (w_idx >= 254)).sum())
    print(f"{name:12s} key px={int(keymask.sum()):5d} keys={[('#%02X%02X%02X' % tuple(keys[k])) for k in used]} "
          f"exact-roundtrip={'yes' if ok_keys else 'NO'} key-px-on-transparent={on_trans}")
    return ok_keys


if __name__ == "__main__":
    winter_dir, out_dir = sys.argv[1], sys.argv[2]
    safe_out(out_dir)
    ok = all(transplant(n, winter_dir, out_dir) for n in FILES)
    print("ALL KEYS EXACT" if ok else "KEY MISMATCH")
