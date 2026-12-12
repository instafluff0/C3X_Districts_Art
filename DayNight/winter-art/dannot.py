"""Transplant district day/night light annotations onto the new Winter 1200 district art.

usage: dannot.py <winter_1200_dir> <out_annotations_dir> [name ...]     (needs C3X_STOCK_ART)

<name>_lights.pcx = winter art + every pixel of the shipped Winter annotation whose RGB is
exactly one of the LIGHT_KEYS (civ3_city_lights.py only reads those pixels from it; the
interior/transparency mask comes from the plain hour file).

Like the 1200 district sheets: index 254 (#00FF00) outside the tile diamond, 255 (#FF00FF)
inside it, both taken from the winter sheet; key colours get dedicated palette slots; the
original annotation's file name (case included) and 128-byte header are kept.
"""
import os, sys, glob
import numpy as np
from scipy.spatial import cKDTree
from PIL import Image
from civ3pcx import LIGHT_KEYS, GREEN, MAGENTA, build_palette, sanitize_palette, save_pcx, validate
from districts import CONF, available
from paths import safe_out

WV = np.array([0.30, 0.59, 0.11]) ** 0.5 * 1.7


def rgb_of(path):
    im = Image.open(path)
    idx = np.array(im)
    pal = np.array(im.getpalette()[:768], np.uint8).reshape(-1, 3)
    return idx, pal[idx]


def ann_path(name):
    root = CONF[name][0]
    if root is None:
        raise SystemExit(f"{name} is a scenario-only sheet: set SCENARIO_STOCK_ART")
    hits = [p for p in glob.glob(f"{root}/Winter/Annotations/*")
            if os.path.basename(p).lower() == f"{name.lower()}_lights.pcx"]
    return hits[0] if hits else None


def transplant(name, winter_dir, out_dir):
    src_ann = ann_path(name)
    if src_ann is None:
        return None
    a_idx, a_rgb = rgb_of(src_ann)
    wp = [p for p in glob.glob(f"{winter_dir}/*") if os.path.splitext(os.path.basename(p))[0] == name][0]
    w_idx, w_rgb = rgb_of(wp)
    assert a_idx.shape == w_idx.shape, (name, a_idx.shape, w_idx.shape)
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
    idx[trans & (w_idx == 254)] = 254
    idx[body] = lab
    pal = np.zeros((256, 3), np.uint8)
    pal[:len(pal_body)] = pal_body
    for j, k in enumerate(used):
        slot = len(pal_body) + j
        assert slot < 254
        pal[slot] = keys[k]
        idx[key_id == k] = slot
    pal[254], pal[255] = GREEN, MAGENTA
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, os.path.basename(src_ann))
    save_pcx(dst, idx, pal, src_ann)

    # verify: key pixels round-trip exactly and nothing else matches a key; both masks kept
    c_idx, chk = rgb_of(dst)
    ok_keys = all(np.array_equal(np.all(chk == c, -1), np.all(a_rgb == c, -1)) for c in keys)
    probs = [p for p in validate(dst) if "light-key" not in p]  # key slots are intended here
    for i in range(254):
        if tuple(int(v) for v in pal[i]) in (GREEN, MAGENTA):
            probs.append(f"pal[{i}] is green/magenta")
    if not np.array_equal(c_idx == 254, trans & (w_idx == 254)): probs.append("254 mask")
    if not np.array_equal(c_idx == 255, trans & (w_idx == 255)): probs.append("255 mask")
    if not ok_keys: probs.append("key pixels not exact")
    err = np.abs(chk[body].astype(int) - w_rgb[body].astype(int)).mean()
    print(f"{os.path.basename(dst):40s} {'OK ' if not probs else 'BAD'} key px={int(keymask.sum()):5d} "
          f"keys={len(used)} key-on-transparent={int((keymask & (w_idx >= 254)).sum()):3d} qerr={err:.2f} {probs}")
    return not probs


if __name__ == "__main__":
    winter_dir, out_dir = sys.argv[1], sys.argv[2]
    safe_out(out_dir)
    names = sys.argv[3:] or available()
    res = {n: transplant(n, winter_dir, out_dir) for n in names}
    done = [n for n, r in res.items() if r is not None]
    print(f"{len(done)} annotations written; no annotation: {[n for n, r in res.items() if r is None]}")
    print("ALL OK" if all(res[n] for n in done) else "PROBLEMS")
