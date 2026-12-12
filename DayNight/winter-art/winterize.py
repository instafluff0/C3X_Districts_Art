#!/usr/bin/env python3
"""Winterize Civ3 city art (RGB stage; quantization lives in civ3pcx.py).

City / wall sheets are 3 columns x 4 rows of 167x95 cells; rows are eras
(0 ancient, 1 medieval, 2 industrial, 3 modern).

Coverage model (per pixel, 0..1 snow):
  ground   - grass/dirt between buildings (spatially-smoothed green/yellow-green score,
             small enclosed blobs down-weighted)          -> full snow, shade from original L
  warm     - saturated thatch / terracotta / shingle roofs -> snow on lit slopes, grooves kept
  neutral  - low-sat bright surfaces; smooth ones (flat roofs, plazas) get more than busy
             ones (window-gridded walls)
  edgecap  - pixels brighter than what lies just above them (ridges, roof/wall top edges,
             sills) -> classic pixel-art snow caps, thickened 1px downward
  rim      - silhouette fringe -> snow so the sprite melts into the snowy tile
"""
import numpy as np
from scipy.ndimage import gaussian_filter, binary_dilation, label
from wlib import hsv, luma, smoothstep

# Snow ramp (t: 0=deep shadow .. 1=sunlit), anchored to Winter/1200 terrain samples
# (terrain lit snow ~ (226,236,251)..(244,248,253); icy shade ~ (177,210,221)).
SNOW_RAMP_T = np.array([0.00, 0.30, 0.55, 0.78, 0.92, 1.00])
SNOW_RAMP = np.array([
    [62, 72, 98],
    [124, 138, 170],
    [176, 192, 220],
    [214, 226, 244],
    [232, 240, 251],
    [246, 249, 254],
], dtype=np.float32) / 255.0

ROW_H = 95

# Summer -> Winter water colour map: affine RGB fit over every pixel pair of the
# Summer vs Winter wCSO/wSSS/wOOO terrain sheets (mean abs error ~1.7 levels).
WATER_M = np.array([
    [0.5602, 0.3248, 0.2259],
    [0.5589, 0.6607, 0.5747],
    [-0.0210, 0.1084, 0.1118],
], dtype=np.float32)
WATER_B = np.array([-0.1226, 0.0003, 0.1755], dtype=np.float32)


def winter_water(rgb):
    return np.clip(rgb @ WATER_M + WATER_B, 0, 1)


def snow_color(t):
    t = np.clip(t, 0, 1)
    out = np.empty(t.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(t, SNOW_RAMP_T, SNOW_RAMP[:, c])
    return out


def masked_blur(x, opaque, sigma):
    num = gaussian_filter(np.where(opaque, x, 0).astype(np.float32), sigma)
    den = gaussian_filter(opaque.astype(np.float32), sigma)
    return np.where(den > 1e-4, num / np.maximum(den, 1e-4), 0)


# per-era overrides (row index -> params)
ERA = {
    0: dict(warm_cov=0.86, neutral_cov=0.22, flat_cov=0.45),
    1: dict(warm_cov=0.84, neutral_cov=0.24, flat_cov=0.50),
    2: dict(warm_cov=0.30, neutral_cov=0.22, flat_cov=0.62),
    3: dict(warm_cov=0.25, neutral_cov=0.20, flat_cov=0.62),
}

# per-civ profile overrides (keyed by culture tag in the filename)
CIV = {
    "AMER": dict(),
    "EURO": dict(),
    "ASIAN": dict(yellow_ground=1.0),
    "MIDEAST": dict(warm_scale=0.62, veg_h0=56, veg_s0=0.26, blob_min=40),
    "ROMAN": dict(warm_scale=0.66, warm_sat_lo=0.40, warm_sat_hi=0.55,
                  veg_h0=56, veg_s0=0.22, blob_min=40),
}

DEFAULTS = dict(
    veg_sigma=1.4, veg_lo=0.25, veg_hi=0.55, veg_h0=50, veg_s0=0.22,
    apron_px=3, apron_cov=0.9,
    lit_L_lo=0.24, lit_L_hi=0.40, lit_sigma=2.2,
    blob_min=20, blob_keep=0.35,
    yellow_ground=0.0,
    warm_sat_lo=0.34, warm_sat_hi=0.48, warm_scale=1.0,
    warm_L_lo=0.30, warm_L_hi=0.55,
    neutral_L_lo=0.55, neutral_L_hi=0.85,
    ground_cov=0.97, warm_cov=0.88, neutral_cov=0.3, flat_cov=0.5,
    tex_sigma=1.2, tex_lo=0.045, tex_hi=0.11,
    hp_sigma=1.0, hp_gain=4.0, hp_floor=0.35,
    edge_k=3, edge_lo=0.04, edge_hi=0.14, edge_cov=0.80, edge_drip=0.55,
    dark_lo=0.10, dark_hi=0.26,
    rim_cov=0.9, ridge_px=2, ridge_cov=0.85,
    # layout: row height of one era band, and whether rows are eras at all
    row_h=ROW_H, era_rows=True, era_table=None,
    yel_smooth=0.0, yel_relief=0.0, yr_t0=0.25, yr_t1=0.92, yr_gamma=0.85, yel_h=(42, 48, 62, 70), yel_s=(0.40, 0.55), yel_L=(0.50, 0.65), yel_tex=(0.05, 0.10),
    # opt-in extras (off for the city sheets)
    water=0.0, water_h0=128, water_h1=205, water_s0=0.14, water_L0=0.25,
    tree_mode=0.0, tree_h=None, nosnow=None, thin_guard=0.0, tree_tex_lo=0.05, tree_tex_hi=0.10, tree_L_hi=0.42, tree_cov=0.30,
    g_t0=0.06, g_t1=0.50, g_gamma=0.75,
    r_t0=0.12, r_t1=0.62, r_gamma=0.8,
    desat=0.88, cool=(0.965, 0.985, 1.035),
)


def civ_of(name):
    for k in ("MIDEAST", "ASIAN", "ROMAN", "AMER", "EURO"):
        if k in name.upper():
            return k
    return None


def params_for(name, overrides=None):
    P = dict(DEFAULTS)
    P.update(CIV.get(civ_of(name), {}))
    P.update(overrides or {})
    return P


def shift(a, dy, fill=0):
    out = np.full_like(a, fill)
    if dy > 0:
        out[dy:] = a[:-dy]
    elif dy < 0:
        out[:dy] = a[-dy:]
    else:
        out[:] = a
    return out


def coverage(rgb, trans, P):
    op = ~trans
    h, s, v = hsv(rgb)
    L = luma(rgb)
    H, W = L.shape
    rows = np.arange(H) // P["row_h"]

    def per_row(key):
        if not P["era_rows"]:
            return np.float32(P[key])
        arr = np.empty((H, 1), np.float32)
        for r in range(int(rows.max()) + 1):
            arr[rows == r] = (P["era_table"] or ERA).get(r, {}).get(key, P[key])
        return arr

    rim = op & binary_dilation(trans, iterations=1)

    # ---- ground / vegetation (spatially smoothed so thatch speckle isn't "grass")
    veg_px = (smoothstep(P["veg_h0"], P["veg_h0"] + 12, h) * (1 - smoothstep(165, 185, h))
              * smoothstep(P["veg_s0"], P["veg_s0"] + 0.16, s))
    if P["yellow_ground"] > 0:  # bright saturated yellow dirt paths (Asian sets)
        yh, ys, yl = P["yel_h"], P["yel_s"], P["yel_L"]
        yel = (smoothstep(yh[0], yh[1], h) * (1 - smoothstep(yh[2], yh[3], h))
               * smoothstep(ys[0], ys[1], s) * smoothstep(yl[0], yl[1], L))
        if P["yel_smooth"] > 0:  # sand lots are smooth; sandstone walls are busy (arches, joints)
            y1 = masked_blur(L, op, 1.2)
            y2 = masked_blur(L * L, op, 1.2)
            ystd = np.sqrt(np.maximum(y2 - y1 * y1, 0))
            yel = yel * (1 - P["yel_smooth"] * smoothstep(P["yel_tex"][0], P["yel_tex"][1], ystd))
        yel_frac = (yel * P["yellow_ground"] > veg_px).astype(np.float32)
        veg_px = np.maximum(veg_px, yel * P["yellow_ground"])
    else:
        yel_frac = np.zeros_like(L)
    veg_px = np.where(op, veg_px, 0)
    # Firaxis' yellow-green ambient makes shaded walls dark olive, same as shaded grass.
    # Dark candidates only count when they sit next to *lit* grass.
    lit = smoothstep(P["lit_L_lo"], P["lit_L_hi"], L)
    near_lit = smoothstep(0.06, 0.22, masked_blur(veg_px * lit, op, P["lit_sigma"]))
    veg_px = veg_px * (lit + (1 - lit) * near_lit)
    veg_sm = masked_blur(veg_px, op, P["veg_sigma"])
    ground = smoothstep(P["veg_lo"], P["veg_hi"], veg_sm)
    # connectivity: small blobs that don't reach the open edge are probably shaded walls
    lab, nlab = label(ground > 0.5)
    if nlab:
        sizes = np.bincount(lab.ravel(), minlength=nlab + 1)
        touches = np.zeros(nlab + 1, bool)
        touches[np.unique(lab[rim & (lab > 0)])] = True
        weak = (sizes < P["blob_min"]) & ~touches
        weak[0] = False
        ground = np.where(weak[lab], ground * P["blob_keep"], ground)

    # ---- thin structures (opt-in): pylons, cranes, scaffolds are not ground even if olive/yellow
    thin = np.zeros_like(L)
    if P["thin_guard"] > 0:  # straight edge of a big region ~0.5 opaque; 1-2px lattice ~0.1-0.3
        op_frac = gaussian_filter(op.astype(np.float32), 2.5)
        tp = np.pad(trans, 1, constant_values=True)
        n8 = sum(tp[1 + dy:1 + dy + H, 1 + dx:1 + dx + W].astype(np.float32)
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)
        lattice = masked_blur(smoothstep(2.5, 4.5, n8), op, 1.2)
        thin = P["thin_guard"] * np.maximum(1 - smoothstep(0.25, 0.42, op_frac), smoothstep(0.30, 0.50, lattice))
        ground = ground * (1 - thin)

    # ---- trees (opt-in): textured / darker vegetation stays green, gets dusted instead
    tree = np.zeros_like(L)
    if P["tree_mode"] > 0:
        a1 = masked_blur(L, op, 1.0)
        a2 = masked_blur(L * L, op, 1.0)
        tstd = np.sqrt(np.maximum(a2 - a1 * a1, 0))
        th = P["tree_h"] or (P["veg_h0"] - 8, P["veg_h0"] + 8)
        veg_raw = (smoothstep(th[0], th[1], h) * (1 - smoothstep(165, 185, h))
                   * smoothstep(P["veg_s0"], P["veg_s0"] + 0.16, s))
        tree = veg_raw * np.maximum(smoothstep(P["tree_tex_lo"], P["tree_tex_hi"], tstd),
                                    1 - smoothstep(P["tree_L_hi"] - 0.08, P["tree_L_hi"], L))
        tree = np.clip(masked_blur(np.where(op, tree, 0), op, 0.8) * 1.4, 0, 1) * P["tree_mode"] * op
        ground = ground * (1 - tree)

    # ---- water (opt-in): recoloured like Winter terrain water, never snowed
    water = np.zeros_like(L)
    if P["water"] > 0:
        water = (smoothstep(P["water_h0"], P["water_h0"] + 10, h) * (1 - smoothstep(P["water_h1"] - 10, P["water_h1"], h))
                 * smoothstep(P["water_s0"], P["water_s0"] + 0.10, s) * smoothstep(P["water_L0"], P["water_L0"] + 0.12, L))
        water = water * P["water"] * op

    # ---- saturated warm roof materials: thatch / terracotta / shingles
    warm_h = np.where(h > 330, 1.0, 1 - smoothstep(52, 60, h))
    warm = warm_h * smoothstep(P["warm_sat_lo"], P["warm_sat_hi"], s)
    warm_up = smoothstep(P["warm_L_lo"], P["warm_L_hi"], L)

    # ---- neutral / low-sat bright surfaces
    neutral_up = smoothstep(P["neutral_L_lo"], P["neutral_L_hi"], L)
    m1 = masked_blur(L, op, P["tex_sigma"])
    m2 = masked_blur(L * L, op, P["tex_sigma"])
    lstd = np.sqrt(np.maximum(m2 - m1 * m1, 0))
    smooth = 1 - smoothstep(P["tex_lo"], P["tex_hi"], lstd)
    hp = L - masked_blur(L, op, P["hp_sigma"])
    groove = np.clip(1 + P["hp_gain"] * hp, P["hp_floor"], 1)

    # ---- edge caps: brighter than what's just above (sky counts as dark)
    Lt = np.where(trans, 0.0, L)
    above = sum(shift(Lt, k) for k in range(1, P["edge_k"] + 1)) / P["edge_k"]
    rise = L - above
    edge = smoothstep(P["edge_lo"], P["edge_hi"], rise) * smoothstep(0.20, 0.34, L) * op
    edge = np.maximum(edge, shift(edge, 1) * P["edge_drip"] * smoothstep(0.18, 0.30, L))

    c_ground = ground * P["ground_cov"]
    c_warm = (1 - ground) * warm * warm_up * per_row("warm_cov") * P["warm_scale"] * groove
    c_neut = (1 - ground) * (1 - warm) * neutral_up * (
        per_row("neutral_cov") + per_row("flat_cov") * smooth) * groove
    c_edge = (1 - ground) * edge * P["edge_cov"] * (1 - 0.75 * thin)
    c_tree = tree * P["tree_cov"] * smoothstep(0.30, 0.55, L)
    cov = np.maximum.reduce([c_ground, c_warm, np.minimum(c_neut, 0.92), c_edge, c_tree])

    # dark detail guard (windows, doorways, deep wall shadow) — unless shadowed ground
    cov = cov * np.maximum(smoothstep(P["dark_lo"], P["dark_hi"], L), ground)

    # silhouette rim (ground fringe at sides/bottom) and ridge caps (top silhouette)
    above_trans = np.zeros_like(trans)
    for k in range(1, P["ridge_px"] + 1):
        above_trans |= shift(trans, k, fill=False)
    ridge = op & above_trans & (L > 0.22)
    below_trans = np.zeros_like(trans)
    for k in range(1, P["apron_px"] + 1):
        below_trans |= shift(trans, -k, fill=False)
    apron = op & below_trans & (L > 0.16)
    keep = 1 - thin  # thin structures: no rim/apron blanket, lighter ridge caps
    cov = np.where(rim & (L > 0.18), np.maximum(cov, P["rim_cov"] * np.maximum(ground, 0.75) * keep), cov)
    cov = np.where(apron, np.maximum(cov, P["apron_cov"] * keep), cov)
    cov = np.where(ridge, np.maximum(cov, P["ridge_cov"] * (1 - 0.5 * thin)), cov)
    cov = np.minimum(cov, 1 - 0.65 * thin)  # lattices/wires: frosted, not blanketed
    cov = cov * (1 - water)
    if P["nosnow"] is not None:  # hand-picked details (e.g. a painted crane) that must keep their colour
        ns = P["nosnow"]
        cov = cov * (~ns if ns.dtype == bool else (1 - ns))
    return np.clip(cov, 0, 1), dict(ground=ground, warm=warm, rim=rim | apron, ridge=ridge, edge=edge, L=L,
                                    tree=tree, water=water, thin=thin, yel_frac=masked_blur(yel_frac, op, 1.0))


def winterize(rgb, trans, P=None):
    P = dict(DEFAULTS, **(P or {}))
    cov, d = coverage(rgb, trans, P)
    L, ground = d["L"], d["ground"]

    # snow brightness from original shading (keeps form + texture)
    t_ground = np.clip((L - P["g_t0"]) / (P["g_t1"] - P["g_t0"]), 0, 1) ** P["g_gamma"]
    t_roof = np.clip((L - P["r_t0"]) / (P["r_t1"] - P["r_t0"]), 0, 1) ** P["r_gamma"]
    if P["yel_relief"] > 0:  # sand/sandstone: keep its relief as snow shading instead of flat white
        t_wide = np.clip((L - P["yr_t0"]) / (P["yr_t1"] - P["yr_t0"]), 0, 1) ** P["yr_gamma"]
        yf = d["yel_frac"] * P["yel_relief"]
        t_ground = t_ground * (1 - yf) + t_wide * yf
    t = ground * t_ground + (1 - ground) * t_roof
    t = np.where(d["rim"] & (ground < 0.5), np.maximum(t, 0.8), t)
    t = np.maximum(t, d["edge"] * 0.85)  # caps read as lit snow
    sn = snow_color(t)

    # winter grade for the un-snowed material (cooler, a bit less saturated)
    gray = L[..., None]
    base = gray + (rgb - gray) * P["desat"]
    base = np.clip(base * np.array(P["cool"], np.float32), 0, 1)
    if P["water"] > 0:
        w = d["water"][..., None]
        base = base * (1 - w) + winter_water(rgb) * w

    out = base * (1 - cov[..., None]) + sn * cov[..., None]
    out[trans] = rgb[trans]
    d["cov"] = cov
    return out, d
