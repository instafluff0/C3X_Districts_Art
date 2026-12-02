"""Independent strict validator for the winter district set (own RLE decoder, not PIL).

usage: dvalidate.py <season_dir>      (checks <season_dir>/1200, every hour folder, Annotations)
       needs C3X_STOCK_ART (and SCENARIO_STOCK_ART for the scenario-only sheets)

Reference = the stock Winter/1200 sheet of the same name (base game or scenario);
for annotations the header reference is the stock annotation itself.
Sheets that are not part of this winter set (not in districts.CONF, e.g. NaturalWonders,
which has its own winter art) are listed as skipped.
  * header fields (except the informational screen size) identical to the reference
  * RLE runs never cross scanlines, no trailing bytes, 0x0C palette marker
  * pal[254] = #00FF00, pal[255] = #FF00FF, no entry 0..253 equal to magenta/green
  * sheets: no entry 0..253 equal to a light-key colour (civ3_city_lights matches keys by RGB)
  * 1200: index-254 mask and index-255 mask identical to the reference (green outside the
    diamond, magenta inside)
  * hours: transparency all on 255 (like the shipped hour files), no pixel on 254, and the
    transparency mask identical to the reference's 254|255 mask
  * annotations: same masks as the 1200 sheet except where light-key pixels sit
  * PIL decodes the same indices
"""
import sys, os, glob, struct
import numpy as np
from PIL import Image
from civ3pcx import FORBIDDEN, LIGHT_KEYS
from districts import CONF

GREEN, MAGENTA = (0, 255, 0), (255, 0, 255)


def decode(path):
    raw = open(path, "rb").read()
    h = raw[:128]
    xmin, ymin, xmax, ymax = struct.unpack("<4H", h[4:12])
    hdr = dict(man=h[0], ver=h[1], enc=h[2], bpp=h[3], win=(xmin, ymin, xmax, ymax),
               dpi=struct.unpack("<2H", h[12:16]), planes=h[65], bpl=struct.unpack("<H", h[66:68])[0],
               palinfo=struct.unpack("<H", h[68:70])[0], screen=struct.unpack("<2H", h[70:74]))
    w, hgt = xmax - xmin + 1, ymax - ymin + 1
    marker = raw[-769]
    pal = np.frombuffer(raw[-768:], np.uint8).reshape(256, 3)
    data = raw[128:-769]
    i = 0; rows = []; crossings = 0
    n = hdr["bpl"] * hdr["planes"]
    for _ in range(hgt):
        line = bytearray()
        while len(line) < n:
            b = data[i]; i += 1
            if b >= 0xC0:
                c = b & 0x3F; v = data[i]; i += 1
                if len(line) + c > n: crossings += 1
                line += bytes([v]) * c
            else:
                line.append(b)
        rows.append(np.frombuffer(bytes(line[:w]), np.uint8))
    return hdr, np.stack(rows), pal, crossings, len(data) - i, marker


def ref_path(name):
    root = CONF[name][0]
    if root is None:
        raise SystemExit(f"{name} is a scenario-only sheet: set SCENARIO_STOCK_ART")
    return [p for p in glob.glob(f"{root}/Winter/1200/*") if os.path.splitext(os.path.basename(p))[0] == name][0]


def check(path, kind, name):
    oh, oi, _, _, _, _ = decode(ref_path(name))
    if kind == "ann":  # annotations keep their own original header (a few differ in dpi)
        from dannot import ann_path
        oh = decode(ann_path(name))[0]
    nh, ni, npal, cross, trail, marker = decode(path)
    probs = []
    for k in oh:
        if k != "screen" and oh[k] != nh[k]:
            probs.append(f"hdr {k}: {oh[k]} -> {nh[k]}")
    if marker != 0x0C: probs.append("no palette marker")
    if cross: probs.append(f"{cross} RLE runs cross scanlines")
    if trail: probs.append(f"{trail} trailing bytes")
    if tuple(npal[254]) != GREEN: probs.append(f"pal254={tuple(npal[254])}")
    if tuple(npal[255]) != MAGENTA: probs.append(f"pal255={tuple(npal[255])}")
    bad_set = FORBIDDEN if kind != "ann" else {GREEN, MAGENTA}
    bad = [i for i in range(254) if tuple(int(v) for v in npal[i]) in bad_set]
    if bad: probs.append(f"forbidden colours at {bad}")
    o254, o255 = oi == 254, oi == 255
    if kind == "1200":
        if not np.array_equal(ni == 254, o254): probs.append(f"254 mask differs ({int(((ni == 254) != o254).sum())} px)")
        if not np.array_equal(ni == 255, o255): probs.append(f"255 mask differs ({int(((ni == 255) != o255).sum())} px)")
    elif kind == "hour":
        if (ni == 254).any(): probs.append(f"{int((ni == 254).sum())} px on 254")
        if not np.array_equal(ni == 255, o254 | o255): probs.append(f"transparency differs ({int(((ni == 255) != (o254 | o255)).sum())} px)")
    else:
        rgb = npal[ni]
        key = np.zeros(ni.shape, bool)
        for c in LIGHT_KEYS: key |= np.all(rgb == np.array(c, np.uint8), -1)
        if not np.array_equal((ni == 254) & ~key, o254 & ~key): probs.append("254 mask differs")
        if not np.array_equal((ni == 255) & ~key, o255 & ~key): probs.append("255 mask differs")
        if ((ni >= 254) & key).any(): probs.append("key px on reserved index")
    if not np.array_equal(np.array(Image.open(path)), ni): probs.append("PIL decode disagrees")
    return probs


if __name__ == "__main__":
    season = sys.argv[1]
    n_ok = n_all = 0
    skipped = []
    for d in sorted(os.listdir(season)):
        dd = os.path.join(season, d)
        if not os.path.isdir(dd): continue
        kind = "1200" if d == "1200" else "ann" if d == "Annotations" else "hour"
        for p in sorted(glob.glob(os.path.join(dd, "*"))):
            if not p.lower().endswith(".pcx"):
                print("FAIL non-PCX file", p); n_all += 1; continue
            name = os.path.splitext(os.path.basename(p))[0]
            if kind == "ann": name = name[:-len("_lights")]
            elif name.lower().endswith("_lights"):
                print("FAIL stray lights file", p); n_all += 1; continue
            if name not in CONF:
                skipped.append(f"{d}/{os.path.basename(p)}"); continue
            probs = check(p, kind, name)
            n_all += 1; n_ok += not probs
            if probs: print(f"FAIL {d}/{os.path.basename(p)}: {'; '.join(probs)}")
        print(f"{d}: checked")
    if skipped:
        print(f"skipped {len(skipped)} file(s) outside this winter set: {skipped[:5]}")
    print(f"{n_ok}/{n_all} PASS" + ("  ALL PASS" if n_ok == n_all else "  FAILURES"))
