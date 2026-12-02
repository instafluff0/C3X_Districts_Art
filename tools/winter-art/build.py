"""Build Winter/1200 city sheets into an output folder (never touches the game tree).

usage: build.py <out_dir> [name ...]     (needs C3X_STOCK_ART; also writes <out_dir>/_preview/*.png)
"""
import os, sys, numpy as np
from PIL import Image
from wlib import load
from paths import DN, safe_out
ORIG = f"{DN}/Winter/1200"  # stock city sheets (= the Firaxis Art/Cities originals)
from winterize import winterize, params_for
from civ3pcx import quantize_sheet, save_pcx, validate
import preview

FILES = ["rAMER", "rASIAN", "rEURO", "rMIDEAST", "rROMAN",
         "AMERWALL", "ASIANWALL", "EUROWALL", "MIDEASTWALL", "ROMANWALL"]

out_dir = safe_out(sys.argv[1])
only = sys.argv[2:] or FILES
os.makedirs(out_dir, exist_ok=True)
os.makedirs(os.path.join(out_dir, "_preview"), exist_ok=True)
tiles = preview.tiles_default()

for n in only:
    src = f"{ORIG}/{n}.PCX"
    im, idx0, pal0, rgb, trans = load(src)
    out, d = winterize(rgb, trans, params_for(n))
    u8 = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
    idx, pal = quantize_sheet(u8, trans)
    dst = os.path.join(out_dir, f"{n}.PCX")
    save_pcx(dst, idx, pal, src)
    probs = validate(dst, trans)
    # quantization error
    q = pal[idx][~trans].astype(int); e = np.abs(q - u8[~trans].astype(int)).mean()
    print(f"{n:12s} {'OK ' if not probs else 'BAD'} colors={len(np.unique(idx[~trans]))} qerr={e:.2f} {probs}")
    a = preview.compose((rgb * 255).astype(np.uint8), trans, tiles)
    _, _, _, nrgb, ntr = load(dst)
    b = preview.compose((nrgb * 255).astype(np.uint8), ntr, tiles)
    img = np.concatenate([a, np.full((6, a.shape[1], 3), 30, np.uint8), b], 0)
    Image.fromarray(img).save(os.path.join(out_dir, "_preview", f"{n}.png"))
