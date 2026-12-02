"""Build Winter/1200 C3X district sheets into an output folder (never touches the game tree).

usage: districts.py <out_dir> [name ...]

Sources (the originals the snow is painted onto):
  * $C3X_STOCK_ART/Districts/Winter/1200       stock C3X R28 sheets (Summer/Fall/Spring are
                                               byte-identical)
  * $SCENARIO_STOCK_ART/Districts/Winter/1200  Instafluff_Scenario before the winter art, for the
                                               4 scenario-only sheets (skipped when unset; the
                                               shared sheets are byte-identical to the base game)

Transparency in district sheets: index 254 (#00FF00) outside the tile diamond and index 255
(#FF00FF) inside it. Both masks are kept exactly; opaque pixels only use 0..253.
"""
import os, sys, glob
import numpy as np
from PIL import Image
from wlib import load
from winterize import winterize, params_for
from civ3pcx import quantize_sheet, save_pcx, validate

import paths
BASE = os.path.join(paths.STOCK_ART, "Districts")
SCEN = os.path.join(paths.SCENARIO_STOCK_ART, "Districts") if paths.SCENARIO_STOCK_ART else None
SCEN_ONLY = ["SolarFarm", "TechnologyPark", "WondersCustom", "WondersCustomTall"]

# District-wide tuning. Most district art stands on a sand lot and has sandstone *walls*
# (the city sheets are mostly thatch *roofs*), so: sand lots count as ground, and warm
# material is snowed less in the early eras. Neighborhoods keep the city profile.
DIST = dict(yellow_ground=1.0, yel_smooth=1.0, yel_h=(34, 40, 64, 72), yel_s=(0.40, 0.50),
            yel_L=(0.34, 0.48), yel_tex=(0.13, 0.22), yel_relief=1.0,
            tree_mode=1.0, tree_h=(50, 62), thin_guard=1.0, keep_red=0.6,
            era_table={0: dict(warm_cov=0.62, neutral_cov=0.22, flat_cov=0.45),
                       1: dict(warm_cov=0.62, neutral_cov=0.24, flat_cov=0.50),
                       2: dict(warm_cov=0.30, neutral_cov=0.22, flat_cov=0.62),
                       3: dict(warm_cov=0.25, neutral_cov=0.20, flat_cov=0.62)})

# Rows are not eras on these sheets: one middle-of-the-road profile for all rows.
NON_ERA = dict(era_rows=False, warm_cov=0.55, neutral_cov=0.22, flat_cov=0.55)

# name -> (source root, overrides). Anything not listed here is left alone.
CONF = {
    "Abandoned": (BASE, dict(row_h=64)),
    "Aerodrome": (BASE, dict(row_h=64)),
    "Bridge": (BASE, dict(row_h=112)),
    "Campus": (BASE, dict(row_h=64)),
    "Canal": (BASE, dict(row_h=112, water=1.0)),
    "DataCenter": (BASE, dict(row_h=64)),
    "DistributionHub": (BASE, dict(row_h=64)),
    "Encampment": (BASE, dict(row_h=64)),
    # pylons/poles stand in the top part of each 88px cell: keep their colour, light frost only
    "EnergyGrid": (BASE, dict(row_h=88, pylon_zone=44)),
    "GreatWall": (BASE, dict(NON_ERA, row_h=88, warm_cov=0.22, neutral_cov=0.15, flat_cov=0.35,
                             yellow_ground=0.0, edge_lo=0.08, edge_hi=0.20)),
    "IndustrialZone": (BASE, dict(row_h=64)),
    "OffshoreExtractionZone": (BASE, dict(NON_ERA, row_h=64)),
    "Park": (BASE, dict(row_h=64, tree_mode=1.0, water=1.0)),
    "Port_NE": (BASE, dict(row_h=64)),
    "Port_NW": (BASE, dict(row_h=64)),
    "Port_SE": (BASE, dict(row_h=64)),
    "Port_SW": (BASE, dict(row_h=64)),
    "SkiResort": (BASE, dict(NON_ERA, row_h=88)),
    "SmallWonders": (BASE, dict(NON_ERA, row_h=64, yellow_ground=0.0)),
    "WaterPark": (BASE, dict(NON_ERA, row_h=88, water=1.0)),
    # the yellow construction crane (row 3, col 0) is the same yellow as sand: keep it unsnowed
    "WonderDistrict": (BASE, dict(row_h=64, nosnow_boxes=[(30, 200, 55, 241)])),
    "Wonders": (BASE, dict(NON_ERA, row_h=64, tree_mode=1.0, yellow_ground=0.0)),
    "Wonders_2": (BASE, dict(NON_ERA, row_h=64, yellow_ground=0.0)),
    "Wonders_3": (BASE, dict(NON_ERA, row_h=64, water=1.0, yellow_ground=0.0)),
    # scenario-only sheets
    "SolarFarm": (SCEN, dict(row_h=64)),
    "TechnologyPark": (SCEN, dict(row_h=64)),
    "WondersCustom": (SCEN, dict(NON_ERA, row_h=64, yellow_ground=0.0)),
    "WondersCustomTall": (SCEN, dict(NON_ERA, row_h=88, tree_mode=1.0, yellow_ground=0.0)),
}
for civ in ("AMER", "ASIAN", "EURO", "MIDEAST", "ROMAN"):
    CONF[f"CentralRailHub_{civ}"] = (BASE, dict(row_h=64))
    CONF[f"CommercialHub_{civ}"] = (BASE, dict(row_h=64))
    CONF[f"EntertainmentComplex_{civ}"] = (BASE, dict(row_h=64))
    CONF[f"HolySite_{civ}"] = (BASE, dict(NON_ERA, row_h=64, water=1.0))
    CONF[f"Neighborhood_{civ}"] = (BASE, dict(row_h=64))

# Deliberately untouched: NaturalWonders (already has winter art), templates, WindFarm (empty).
SKIP = ["NaturalWonders", "_template", "_template_natural_wonders", "HolySite_template", "WindFarm"]


def available(names=None):
    """The names to build by default: every CONF sheet whose source folder is set."""
    names = names or sorted(CONF)
    skipped = [n for n in names if CONF[n][0] is None]
    if skipped:
        print(f"SCENARIO_STOCK_ART not set: skipping the scenario-only sheets {skipped}", flush=True)
    return [n for n in names if CONF[n][0] is not None]


def src_path(name, root=None):
    root = root or CONF[name][0]
    if root is None:
        raise SystemExit(f"{name} is a scenario-only sheet: set SCENARIO_STOCK_ART")
    hits = [p for p in glob.glob(f"{root}/Winter/1200/*") if os.path.splitext(os.path.basename(p))[0] == name]
    assert len(hits) == 1, (name, hits)
    return hits[0]


def protected_mask(name, shape):
    m = np.zeros(shape, bool)
    if "EntertainmentComplex" not in name:
        return m
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "DayNight_patched"))
    from protected_pixels import PROTECTED_RANGES_ENT_COMPLEX
    for (x1, y1), (x2, y2) in PROTECTED_RANGES_ENT_COMPLEX:
        m[min(y1, y2):max(y1, y2) + 1, min(x1, x2):max(x1, x2) + 1] = True
    return m


def build_one(name, out_dir, overrides=None, keep_protected=True):
    src = src_path(name)
    im, idx0, pal0, rgb, trans = load(src)
    base = {} if name.startswith("Neighborhood_") else DIST
    P = params_for(name, dict(base, **CONF[name][1], **(overrides or {})))
    from wlib import hsv as _hsv
    hh, ss, _ = _hsv(rgb)
    LL = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    nos = np.zeros(trans.shape, np.float32)
    zone = P.pop("pylon_zone", None)
    if zone:
        yy = np.arange(trans.shape[0])[:, None] % P["row_h"]
        nos = np.maximum(nos, 0.7 * ((yy < zone) & (hh > 20) & (hh < 75) & (ss > 0.18) & (LL > 0.12) & (LL < 0.7)))
    kr = P.pop("keep_red", 0)
    if kr:  # lacquer / paint / signage reds keep most of their colour (torii, lighthouses, signs)
        nos = np.maximum(nos, kr * (((hh > 340) | (hh < 25)) & (ss > 0.58) & (LL > 0.12)))
    if nos.any():
        P["nosnow"] = nos
    boxes = P.pop("nosnow_boxes", None)
    if boxes:
        P["nosnow"] = np.zeros(trans.shape, bool)
        for x0, y0, x1, y1 in boxes:
            P["nosnow"][y0:y1, x0:x1] = True
    out, d = winterize(rgb, trans, P)
    prot = protected_mask(name, trans.shape) & ~trans
    if keep_protected:
        out[prot] = rgb[prot]
    u8 = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
    idx, pal = quantize_sheet(u8, trans)
    idx[trans & (idx0 == 254)] = 254          # keep the green outside-diamond mask exactly
    dst = os.path.join(out_dir, os.path.basename(src))
    save_pcx(dst, idx, pal, src)
    probs = validate(dst, trans)
    chk = np.array(Image.open(dst))
    if not np.array_equal(chk == 254, idx0 == 254): probs.append("index-254 mask differs")
    if not np.array_equal(chk == 255, trans & (idx0 != 254)): probs.append("index-255 mask differs")
    q = pal[idx][~trans].astype(int)
    e = np.abs(q - u8[~trans].astype(int)).mean()
    print(f"{name:30s} {'OK ' if not probs else 'BAD'} colors={len(np.unique(idx[~trans])):3d} "
          f"qerr={e:.2f} prot={int(prot.sum())} {probs}", flush=True)
    return dst, d


if __name__ == "__main__":
    out_dir = paths.safe_out(sys.argv[1])
    names = sys.argv[2:] or available()
    os.makedirs(out_dir, exist_ok=True)
    for n in names:
        build_one(n, out_dir)
