#!/usr/bin/env python3
"""
civ3_daynight_pcx.py — v4.4 (remove #00FF00 from palette entirely)

Highlights:
- Half-hour (or any divisor of an hour) time slices via --step-minutes.
- Green→Magenta pixel remap (on by default).
- NEW: After pixel remap, ANY palette entries exactly #00FF00 are replaced with black (#000000),
       so #00FF00 no longer exists anywhere in the palette.
- Palette-only tinting; indices preserved (except the optional index remap).
- Noon-neutral zone keeps ~10:00–14:00 close to base 1200.
- --noon-anchor tints relative to the model's noon, and caps every palette entry at its
  1200 brightness, so 1200 stays the brightest hour for every sheet.
- --dawn-gold and --sunset-glow give the two ends of the day their own light: golden after
  sunrise, rose before sunset (without them 07:00 and 17:00 are identical).
- Stronger nighttime blue response using the existing --blue knob,
  with an additional night-only hue shift (blue up, red/green down).

Tested knobs (your current favorites work unchanged):
  --warmth 1.05  --blue 2.0 --darkness 1.1 --desat 0.85 --sat 1.2 --contrast 1.08
  --sunrise-center 5.0 --sunset-center 18.0 --twilight-width 3.0
  --noon-blend 0.7 --noon-sigma 1.0
"""

import argparse
import shutil
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple, Set, Dict, Optional

from PIL import Image
from civ3_city_lights import is_night_hour
import snow_shading
from protected_pixels import PROTECTED_RANGES_ENT_COMPLEX

# Fallback behavior if the palette is full and we cannot allocate a new index
PROTECTED_FALLBACK_NEIGHBOR_RADIUS = 1  # 1 => 3x3 window, 2 => 5x5, etc.
PROTECTED_GAP_BRIDGE = 1

from collections import defaultdict, Counter
from math import sqrt


# --------------------------- Helpers for protected ranges ---------------------------

def _bridge_small_gaps(
    ranges: Sequence[Tuple[Tuple[int, int], Tuple[int, int]]],
    max_gap: int,
) -> List[Tuple[Tuple[int, int], Tuple[int, int]]]:
    """
    Merge/bridge adjacent horizontal ranges on the same scanline (same y)
    when the gap between them is <= max_gap. Ranges are inclusive.
    Input items are ((x1, y), (x2, y)). Non-horizontal ranges are kept as-is.
    """
    if max_gap <= 0 or not ranges:
        return list(ranges)

    by_y = defaultdict(list)
    for (x1, y1), (x2, y2) in ranges:
        if y1 != y2:
            # Not horizontal; keep separate
            by_y[(y1, y2, 'nonh')].append((min(x1, x2), max(x1, x2), y1, y2))
            continue
        by_y[y1].append((min(x1, x2), max(x1, x2)))

    out: List[Tuple[Tuple[int, int], Tuple[int, int]]] = []

    # Re-emit any non-horizontal entries unchanged
    for key, spans in list(by_y.items()):
        if isinstance(key, tuple) and key[-1] == 'nonh':
            for x1, x2, y1, y2 in spans:
                out.append(((x1, y1), (x2, y2)))
            del by_y[key]

    # Bridge gaps on horizontal scanlines
    for y, spans in by_y.items():
        spans.sort()
        cur_x1, cur_x2 = spans[0]
        for nx1, nx2 in spans[1:]:
            gap = nx1 - cur_x2 - 1  # inclusive ranges
            if gap <= max_gap:
                cur_x2 = max(cur_x2, nx2)
            else:
                out.append(((cur_x1, y), (cur_x2, y)))
                cur_x1, cur_x2 = nx1, nx2
        out.append(((cur_x1, y), (cur_x2, y)))

    return out


def clamp_byte(x: float) -> int:
    return int(max(0, min(255, round(x))))


def _nudge_if_reserved(nrgb, reserved_set, orig_rgb):
    if nrgb in reserved_set:
        # Nudge 1 toward original to avoid exact collision
        r0, g0, b0 = orig_rgb
        r, g, b = nrgb

        def nudge(c, c0):
            return clamp_byte(c - 1 if c > c0 else c + 1 if c < c0 else c)

        return (nudge(r, r0), nudge(g, g0), nudge(b, b0))
    return nrgb


def _rgb_of_index(pal: List[int], idx: int) -> Tuple[int, int, int]:
    return pal[3 * idx], pal[3 * idx + 1], pal[3 * idx + 2]


def _color_dist2(a: Tuple[int, int, int], b: Tuple[int, int, int]) -> float:
    dr, dg, db = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    return dr * dr + dg * dg + db * db


def _index_pixel_counts(im: Image.Image) -> Dict[int, int]:
    colors = im.getcolors(maxcolors=256 * 256) or []
    return {int(idx): int(cnt) for (cnt, idx) in colors}


def _indices_used_in_coords(
    im: Image.Image,
    ranges: Sequence[Tuple[Tuple[int, int], Tuple[int, int]]],
) -> Set[int]:
    w, h = im.size
    px = im.load()
    s: Set[int] = set()
    for (x1, y1), (x2, y2) in ranges:
        x_start, x_end = (x1, x2) if x1 <= x2 else (x2, x1)
        y_start, y_end = (y1, y2) if y1 <= y2 else (y2, y1)
        for y in range(max(0, y_start), min(h, y_end + 1)):
            for x in range(max(0, x_start), min(w, x_end + 1)):
                s.add(int(px[x, y]))
    return s


def _find_nearest_index(
    pal: List[int],
    src_idx: int,
    allowed: Iterable[int],
) -> Optional[int]:
    src_rgb = _rgb_of_index(pal, src_idx)
    best = None
    best_d2 = 1e18
    for j in allowed:
        if j == src_idx:
            continue
        d2 = _color_dist2(src_rgb, _rgb_of_index(pal, j))
        if d2 < best_d2:
            best_d2 = d2
            best = int(j)
    return best


def _used_palette_indices(im: Image.Image) -> Set[int]:
    """
    Return the set of palette indices actually used by the image.
    """
    colors = im.getcolors(maxcolors=256 * 256) or []
    used: Set[int] = set()
    for _, idx in colors:
        used.add(int(idx))
    return used


def _free_palette_slots(
    im: Image.Image,
    pal: List[int],
    needed: int,
    *,
    protected_source_indices: Set[int],  # indices that appear inside protected coords
    reserved_by_color_rgbs: Set[Tuple[int, int, int]],  # magenta/green/light-keys as RGB
) -> int:
    """
    Try to free up to `needed` palette slots by remapping the *least-used* indices
    (that are NOT protected and NOT reserved-by-color) to their nearest-color neighbors.
    Returns the number of slots actually freed. Pixels are rewritten in-place.
    """
    if needed <= 0:
        return 0

    w, h = im.size
    px = im.load()
    counts = _index_pixel_counts(im)
    used_indices = set(counts.keys())

    # Build sets for constraints
    reserved_by_color_indices: Set[int] = set()
    for i in range(256):
        if i in used_indices:
            rgb = (pal[3 * i], pal[3 * i + 1], pal[3 * i + 2])
            if rgb in reserved_by_color_rgbs:
                reserved_by_color_indices.add(i)

    forbidden = set(protected_source_indices) | reserved_by_color_indices

    # Candidates we are allowed to merge away
    candidates = [i for i in used_indices if i not in forbidden]

    if not candidates:
        return 0

    # Sort by ascending usage (least used first)
    candidates.sort(key=lambda i: counts.get(i, 0))

    freed = 0
    allowed_targets = set(used_indices) - forbidden

    for src_idx in candidates:
        if freed >= needed:
            break
        if src_idx not in used_indices:
            continue

        options = allowed_targets - {src_idx}
        if not options:
            continue

        tgt = _find_nearest_index(pal, src_idx, options)
        if tgt is None:
            continue

        # Remap all pixels from src_idx -> tgt
        for y in range(h):
            for x in range(w):
                if px[x, y] == src_idx:
                    px[x, y] = tgt

        used_indices.discard(src_idx)
        allowed_targets.discard(src_idx)
        freed += 1

    return freed


def _sample_neighbor_index(px, x: int, y: int, w: int, h: int, r: int) -> Optional[int]:
    """
    Return the most common palette index in the (2r+1)x(2r+1) neighborhood
    around (x,y), excluding the center pixel. If nothing valid, return None.
    """
    if r <= 0:
        return None
    xs = range(max(0, x - r), min(w, x + r + 1))
    ys = range(max(0, y - r), min(h, y + r + 1))
    counts = Counter()
    for yy in ys:
        for xx in xs:
            if xx == x and yy == y:
                continue
            counts[int(px[xx, yy])] += 1
    return counts.most_common(1)[0][0] if counts else None


def _protect_exact_pixels_by_index(
    im: Image.Image,
    pal: List[int],
    ranges: Sequence[Tuple[Tuple[int, int], Tuple[int, int]]],
    reserved_by_color_rgbs: Set[Tuple[int, int, int]] = set(),
) -> Set[int]:
    """
    Ensure protected coords keep their original (noon) colors by duplicating indices.
    If the palette is full, first free slots by merging least-used non-protected indices
    into nearest neighbors. If still short on slots, fall back to neighbor sampling.
    Returns set of dedicated reserved indices.
    """
    assert im.mode == "P", "Image must be paletted ('P')"
    w, h = im.size
    px = im.load()

    protected_src_indices = _indices_used_in_coords(im, ranges)

    used_now = _used_palette_indices(im)
    free_now = [i for i in range(256) if i not in used_now]
    need = max(0, len(protected_src_indices) - len(free_now))

    if need > 0:
        _ = _free_palette_slots(
            im,
            pal,
            need,
            protected_source_indices=protected_src_indices,
            reserved_by_color_rgbs=reserved_by_color_rgbs,
        )

    # Recompute used/free after freeing
    used = _used_palette_indices(im)
    free_pool = [i for i in range(256) if i not in used]

    index_map: Dict[int, int] = {}
    reserved_indices: Set[int] = set()

    radius = int(PROTECTED_FALLBACK_NEIGHBOR_RADIUS)

    # Duplicate on first encounter of a src index
    for (x1, y1), (x2, y2) in ranges:
        x_start, x_end = (x1, x2) if x1 <= x2 else (x2, x1)
        y_start, y_end = (y1, y2) if y1 <= y2 else (y2, y1)

        for y in range(y_start, y_end + 1):
            if not (0 <= y < h):
                continue
            for x in range(x_start, x_end + 1):
                if not (0 <= x < w):
                    continue

                orig_idx = int(px[x, y])

                dup = index_map.get(orig_idx)
                if dup is not None:
                    px[x, y] = dup
                    continue

                if free_pool:
                    dup_idx = free_pool.pop(0)
                    r, g, b = pal[3 * orig_idx: 3 * orig_idx + 3]
                    pal[3 * dup_idx + 0] = r
                    pal[3 * dup_idx + 1] = g
                    pal[3 * dup_idx + 2] = b
                    index_map[orig_idx] = dup_idx
                    reserved_indices.add(dup_idx)
                    px[x, y] = dup_idx
                    continue

                # LAST RESORT: neighbor sampling
                neighbor_idx = _sample_neighbor_index(px, x, y, w, h, radius)
                if neighbor_idx is not None:
                    px[x, y] = int(neighbor_idx)
                else:
                    print(f"WARNING: No palette slots and no neighbors for ({x},{y}).")

    return reserved_indices


# --------------------------- CLI & helpers ---------------------------

def parse_rgb(s: str) -> Tuple[int, int, int]:
    s = s.strip()
    if s.startswith("#"):
        s = s[1:]
        if len(s) != 6:
            raise ValueError(f"Bad hex color: #{s}")
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore
    if "," in s:
        parts = [p.strip() for p in s.split(",")]
        if len(parts) != 3:
            raise ValueError(f"Bad RGB list: {s}")
        return tuple(int(p) for p in parts)  # type: ignore
    raise ValueError(f"Unrecognized color format: {s}")


def time_labels(step_minutes: int) -> List[str]:
    """
    Generate HHMM labels from step to 23:59 stepwise; exclude 0000; add 2400.
    For step=60: 0100..2300 + 2400
    For step=30: 0030, 0100, 0130..2330 + 2400
    """
    if step_minutes <= 0 or 60 % step_minutes != 0:
        raise ValueError("--step-minutes must be a positive divisor of 60 (e.g., 5,10,15,20,30,60).")
    labels: List[str] = []
    total_minutes = 24 * 60
    m = step_minutes
    while m < total_minutes:
        h = m // 60
        mm = m % 60
        labels.append(f"{h:02d}{mm:02d}")
        m += step_minutes
    labels.append("2400")
    return labels


# --------------------------- TONEMAP MODEL ---------------------------

def _gauss(x: float, mu: float, sigma: float) -> float:
    from math import exp
    if sigma <= 0.0:
        return 0.0
    return exp(-0.5 * ((x - mu) / sigma) ** 2)


def _skewed_gauss(x: float, mu: float, sigma_before: float, sigma_after: float) -> float:
    """A bump with a different width on each side of its peak."""
    return _gauss(x, mu, sigma_before if x < mu else sigma_after)


# Coloured light at the two ends of the day. The warmth bump above is symmetric, so on its own
# 07:00 looks exactly like 17:00. Each glow is a bump in hours, peaking `offset` hours from
# sunrise / sunset, that lifts brightness a little (`bright`), takes back some of the grey
# (`gray`) and night blue (`blue`), and blends every colour part-way (`filter`) toward a copy of
# its own luma tinted `rgb`: a warming photo filter. --dawn-gold and --sunset-glow scale them.
GOLDEN_DAWN = dict(offset=1.0, before=0.8, after=1.4,
                   bright=0.15, gray=0.40, blue=0.85, filter=0.40, rgb=(1.00, 0.78, 0.45))
SUNSET_GLOW = dict(offset=-1.0, before=1.2, after=0.7,
                   bright=0.05, gray=0.25, blue=0.30, filter=0.35, rgb=(1.00, 0.55, 0.45))
SNOW_TWILIGHT_SIGMA = 1.5  # hours: --snow-shading is full at sunrise / sunset and fades by night
GLOW_MIN = 0.005  # weaker than this is treated as none, so night hours stay byte-identical
# Blue-leaning colours (water, snow shade) mostly keep the plain twilight tint, so water doesn't
# turn green and shadows stay cool against the lit surfaces. Coolness is ((g+b)/2 - r) / max;
# the share kept is smoothstep(lo, hi) of it, times top.
GLOW_COOL_PROTECT = (0.06, 0.25, 0.90)  # lo, hi, top


def hour_adjustments(
    hour_value: float,
    *,
    warmth_scale: float,
    blue_scale: float,
    darkness_scale: float,
    desat_scale: float,
    sunrise_center: float,
    sunset_center: float,
    twilight_sigma: float,
    dawn_gold: float = 0.0,
    sunset_glow: float = 0.0,
    sunset_warmth: float = 1.0,
) -> dict:
    """
    hour_value can be fractional (e.g., 19.5 for 19:30). Period is 24h.
    Returns a dict with per-channel multipliers, gray blend, brightness,
    and 'night' + 'blue_push' factors for night-only hue shift.
    """
    from math import cos, pi

    h = hour_value % 24.0

    # Daylight (cosine): 1 at noon, ~0 at midnight
    daylight = max(0.0, cos(pi * (h - 12.0) / 12.0))  # 0..1
    night = 1.0 - daylight

    # Warmth around sunrise/sunset. sunset_warmth scales the evening's share only: it starts
    # after noon, so the noon reference, and with it every morning hour, stays the same.
    dusk = sunset_warmth if h > 12.0 else 1.0
    warmth = 0.85 * (_gauss(h, sunrise_center, twilight_sigma) +
                     dusk * _gauss(h, sunset_center, twilight_sigma))
    warmth *= warmth_scale

    # Brightness: darker at night; scaled by darkness_scale (>1 = darker nights)
    base_brightness = 0.60 + 0.40 * daylight
    night_darkening = 1.0 - (0.12 * (darkness_scale - 1.0) * night)
    brightness = base_brightness * night_darkening

    # Channel multipliers
    r_mul = 0.97 + 0.12 * daylight + 0.30 * warmth
    g_mul = 0.97 + 0.12 * daylight + 0.12 * warmth
    b_mul = 0.97 + 0.12 * daylight - 0.18 * warmth + (0.28 * blue_scale) * night

    # Desaturation (toward gray) stronger at night; scaled by desat_scale
    gray_blend = (0.10 + 0.50 * night) * desat_scale
    gray_blend = min(max(gray_blend, 0.0), 0.85)

    # Night-only blue push factor (extra hue shift at night)
    blue_push = max(0.0, blue_scale - 1.0) * night  # 0 at day, up to (blue-1) at night

    # Golden dawn / rose sunset (see GOLDEN_DAWN); at most one is active at a time
    def _glow(strength: float, cfg: dict, anchor: float) -> float:
        if strength <= 0.0:
            return 0.0
        w = strength * _skewed_gauss(h, anchor + cfg["offset"], cfg["before"], cfg["after"])
        return w if w >= GLOW_MIN else 0.0

    glow_k, glow_rgb = 0.0, (1.0, 1.0, 1.0)
    for w, cfg in ((_glow(dawn_gold, GOLDEN_DAWN, sunrise_center) if h < 12.0 else 0.0, GOLDEN_DAWN),
                   (_glow(sunset_glow, SUNSET_GLOW, sunset_center) if h >= 12.0 else 0.0, SUNSET_GLOW)):
        if w > 0.0:
            brightness *= 1.0 + cfg["bright"] * w
            gray_blend *= 1.0 - cfg["gray"] * w
            blue_push *= 1.0 - cfg["blue"] * w
            glow_k, glow_rgb = cfg["filter"] * w, cfg["rgb"]

    # Clamp gentle bounds
    r_mul = min(max(r_mul, 0.65), 1.45)
    g_mul = min(max(g_mul, 0.65), 1.40)
    b_mul = min(max(b_mul, 0.65), 1.55)

    return dict(
        brightness=brightness,
        r_mul=r_mul,
        g_mul=g_mul,
        b_mul=b_mul,
        gray_blend=gray_blend,
        daylight=daylight,
        night=night,
        blue_push=blue_push,
        glow_k=glow_k,
        glow_rgb=glow_rgb,
    )


def anchor_to_noon(params: dict, noon_params: dict) -> dict:
    """
    Make the tint relative to the model's own noon, so the hours next to 12:00 are never
    brighter than the untouched 1200 art.

    At noon hour_adjustments() still brightens and warms (r/g/b x ~1.15/1.11/1.05 with the
    usual settings), but the 1200 sheets are the source and never go through it. So 1000,
    1100, 1300 and 1400 used to come out brighter and warmer than 1200. This divides the
    brightness and channel multipliers by their noon values, fully at noon and fading out
    with daylight**2, so night (daylight 0) is unchanged and dawn and dusk barely move.
    """
    w = params["daylight"] ** 2
    out = dict(params)
    for k in ("brightness", "r_mul", "g_mul", "b_mul"):
        out[k] = params[k] / (1.0 + (noon_params[k] - 1.0) * w)
    return out


def _luma(rgb: Tuple[float, float, float]) -> float:
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def cap_to_noon(nrgb: Tuple[int, int, int], noon_rgb: Tuple[int, int, int]) -> Tuple[int, int, int]:
    """
    Scale a tinted colour down (hue kept) so it is no brighter than the same palette entry
    at 1200. anchor_to_noon() keeps the hour's average under noon, but the global contrast
    and saturation can still lift the brightest entries (snow, white walls) about 1% over
    noon at 1000-1400. Channels are rounded down, so the result is never brighter.
    """
    y, y_noon = _luma(nrgb), _luma(noon_rgb)
    if y <= y_noon:
        return nrgb
    s = y_noon / y
    return (int(nrgb[0] * s), int(nrgb[1] * s), int(nrgb[2] * s))


def _apply_saturation(rgb: Tuple[float, float, float], sat: float) -> Tuple[float, float, float]:
    r, g, b = rgb
    gray = (r + g + b) / 3.0
    r = gray + (r - gray) * sat
    g = gray + (g - gray) * sat
    b = gray + (b - gray) * sat
    return r, g, b


def _apply_contrast(rgb: Tuple[float, float, float], contrast: float) -> Tuple[float, float, float]:
    r, g, b = rgb
    r = 128 + (r - 128) * contrast
    g = 128 + (g - 128) * contrast
    b = 128 + (b - 128) * contrast
    return r, g, b


def _apply_night_blue_push(
    rgb: Tuple[float, float, float],
    blue_push: float,
) -> Tuple[float, float, float]:
    """
    Extra night-only hue shift:
      - Slightly reduces R and G
      - Increases B
    'blue_push' is ~ (blue_scale - 1) * night, so this is zero in daytime.
    """
    if blue_push <= 0.0:
        return rgb
    r, g, b = rgb
    c = blue_push
    r *= (1.0 - 0.15 * c)
    g *= (1.0 - 0.10 * c)
    b *= (1.0 + 0.35 * c)
    return r, g, b


def _apply_glow_filter(
    rgb: Tuple[float, float, float],
    k: float,
    tint: Tuple[float, float, float],
) -> Tuple[float, float, float]:
    """Blend a colour by k toward a copy of its own luma tinted `tint` (a photo filter)."""
    r, g, b = rgb
    tr, tg, tb = tint
    y = (0.2126 * r + 0.7152 * g + 0.0722 * b) / (0.2126 * tr + 0.7152 * tg + 0.0722 * tb)
    return ((1 - k) * r + k * y * tr, (1 - k) * g + k * y * tg, (1 - k) * b + k * y * tb)


def _cool_protection(rgb: Tuple[int, int, int]) -> float:
    """How much of the plain (glow-free) tint a source colour keeps: see GLOW_COOL_PROTECT."""
    r, g, b = rgb
    lo, hi, top = GLOW_COOL_PROTECT
    cool = ((g + b) / 2.0 - r) / max(1.0, float(max(r, g, b)))
    return top * _smoothstep01((cool - lo) / (hi - lo))


def tint_rgb(
    rgb: Tuple[int, int, int],
    params: dict,
    *,
    sat_boost: float,
    contrast: float,
) -> Tuple[int, int, int]:
    r, g, b = rgb
    r_f = r * params["r_mul"] * params["brightness"]
    g_f = g * params["g_mul"] * params["brightness"]
    b_f = b * params["b_mul"] * params["brightness"]

    gray = (r_f + g_f + b_f) / 3.0
    t = params["gray_blend"]
    r_f = (1 - t) * r_f + t * gray
    g_f = (1 - t) * g_f + t * gray
    b_f = (1 - t) * b_f + t * gray

    # Global saturation, then extra night-only blue hue push, then contrast
    r_f, g_f, b_f = _apply_saturation((r_f, g_f, b_f), sat_boost)
    r_f, g_f, b_f = _apply_night_blue_push((r_f, g_f, b_f), params.get("blue_push", 0.0))
    if params.get("glow_k", 0.0) > 0.0:
        r_f, g_f, b_f = _apply_glow_filter((r_f, g_f, b_f), params["glow_k"], params["glow_rgb"])
    r_f, g_f, b_f = _apply_contrast((r_f, g_f, b_f), contrast)

    return (clamp_byte(r_f), clamp_byte(g_f), clamp_byte(b_f))


# --------------------------- Noon-neutral weighting ---------------------------

def _smoothstep01(t: float) -> float:
    """Cubic smoothstep on [0,1]."""
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return t * t * (3.0 - 2.0 * t)


def _interval_membership(x: float, a: float, b: float, soft: float) -> float:
    """
    Smooth membership of time-of-day x (0..24) inside interval [a,b] (hours),
    with soft edge width 'soft' (hours). Supports wrapped intervals (a>b).
    Returns 0..1.
    """
    x = x % 24.0
    a = a % 24.0
    b = b % 24.0
    soft = max(0.0, soft)

    def segment_membership(x: float, s: float, e: float, soft: float) -> float:
        if soft <= 0.0:
            return 1.0 if (s <= x <= e) else 0.0

        if s - soft <= x < s:
            t = (x - (s - soft)) / soft
            return _smoothstep01(t)

        if s <= x <= e:
            return 1.0

        if e < x <= e + soft:
            t = (x - e) / soft
            return 1.0 - _smoothstep01(t)

        return 0.0

    if a <= b:
        return segment_membership(x, a, b, soft)
    else:
        m1 = segment_membership(x, a, 24.0, soft)
        m2 = segment_membership(x, 0.0, b, soft)
        return max(m1, m2)


def _noon_weight(hour_value: float, blend: float, sigma: float,
                 w_start: float, w_end: float, w_soft: float) -> float:
    """
    Combined noon weight in 0..1:
      - Gaussian around 12:00 with width 'sigma' (hours), scaled by 'blend'.
      - Smooth interval window [w_start, w_end] with soft edges 'w_soft',
        also scaled by 'blend'.
    """
    try:
        h = hour_value % 24.0
    except Exception:
        h = 0.0
    blend = float(blend) if blend is not None else 0.0
    sigma = float(sigma) if sigma is not None else 0.0
    w_start = float(w_start) if w_start is not None else 10.0
    w_end = float(w_end) if w_end is not None else 14.0
    w_soft = max(0.0, float(w_soft) if w_soft is not None else 0.7)

    if blend <= 0.0:
        return 0.0

    from math import exp
    d = abs(h - 12.0)
    d = min(d, 24.0 - d)
    g = exp(-0.5 * (d / sigma) ** 2) if sigma > 0.0 else 0.0
    g *= blend

    window_m = _interval_membership(h, w_start, w_end, w_soft) * blend

    w = max(g, window_m)
    if w < 0.0:
        return 0.0
    if w > 1.0:
        return 1.0
    return w


# --------------------------- Palette helpers ---------------------------

def get_palette(img: Image.Image) -> List[int]:
    pal = img.getpalette()
    if pal is None:
        raise ValueError("Image has no palette (mode must be 'P').")
    if len(pal) < 256 * 3:
        pal = pal + [0] * (256 * 3 - len(pal))
    return pal[:256 * 3]


def set_palette(img: Image.Image, pal: Sequence[int]) -> None:
    if len(pal) != 256 * 3:
        raise ValueError("Palette must be exactly 256*3 entries.")
    img.putpalette(list(pal))


def find_color_index(pal: Sequence[int], color: Tuple[int, int, int]) -> int:
    cr, cg, cb = color
    for i in range(256):
        r, g, b = pal[3 * i: 3 * i + 3]
        if r == cr and g == cg and b == cb:
            return i
    return -1


# --------------------------- Green removal (NEW) ---------------------------

def remap_all_green_to_magenta_and_blacken_palette(
    im: Image.Image,
    pal: List[int],
    *,
    green: Tuple[int, int, int] = (0, 255, 0),
    magenta: Tuple[int, int, int] = (255, 0, 255),
    black: Tuple[int, int, int] = (0, 0, 0),
) -> Image.Image:
    """
    1) Remap pixels from ANY palette index that is exactly green -> magenta index.
    2) Replace ANY palette entry that is exactly green with black.
    This removes #00FF00 from the palette entirely.
    """
    magenta_idx = find_color_index(pal, magenta)
    if magenta_idx < 0:
        return im  # can't remap without magenta entry

    green_indices: List[int] = []
    for i in range(256):
        r, g, b = pal[3 * i: 3 * i + 3]
        if (r, g, b) == green:
            green_indices.append(i)

    if not green_indices:
        return im

    # Remap pixels: any green index -> magenta index
    lut = list(range(256))
    for gi in green_indices:
        lut[gi] = magenta_idx
    im = im.point(lut, mode="P")

    # Replace those palette entries with black
    for gi in green_indices:
        pal[3 * gi + 0] = black[0]
        pal[3 * gi + 1] = black[1]
        pal[3 * gi + 2] = black[2]

    return im


# --------------------------- Core operations ---------------------------

def adjust_palette_for_time(
    pal: List[int],
    hour_value: float,
    reserved_colors: Iterable[Tuple[int, int, int]],
    *,
    reserved_indices: Iterable[int] = (),
    # look controls
    warmth_scale: float,
    blue_scale: float,
    darkness_scale: float,
    desat_scale: float,
    sat_boost: float,
    contrast: float,
    sunrise_center: float,
    sunset_center: float,
    twilight_sigma: float,
    # noon neutral zone controls
    noon_blend: float,
    noon_sigma: float,
    noon_window_start: float,
    noon_window_end: float,
    noon_window_soft: float,
    noon_anchor: bool = False,
    dawn_gold: float = 0.0,
    sunset_glow: float = 0.0,
    sunset_warmth: float = 1.0,
) -> List[int]:
    look = dict(
        sunset_warmth=sunset_warmth,
        warmth_scale=warmth_scale,
        blue_scale=blue_scale,
        darkness_scale=darkness_scale,
        desat_scale=desat_scale,
        sunrise_center=sunrise_center,
        sunset_center=sunset_center,
        twilight_sigma=twilight_sigma,
    )
    params = hour_adjustments(hour_value, **look)
    if noon_anchor:
        params = anchor_to_noon(params, hour_adjustments(12.0, **look))
    # The same hour with the dawn / sunset glow; blended per colour with the plain tint below
    glow = None
    if dawn_gold > 0.0 or sunset_glow > 0.0:
        glow = hour_adjustments(hour_value, **look, dawn_gold=dawn_gold, sunset_glow=sunset_glow)
        if glow["glow_k"] == 0.0:
            glow = None
        elif noon_anchor:
            glow = anchor_to_noon(glow, hour_adjustments(12.0, **look))
    reserved_color_set = set(reserved_colors)
    reserved_index_set = set(int(i) for i in reserved_indices)

    noon_w = _noon_weight(
        hour_value, noon_blend, noon_sigma,
        noon_window_start, noon_window_end, noon_window_soft
    )

    sat_eff = 1.0 + (sat_boost - 1.0) * (1.0 - noon_w)
    contrast_eff = 1.0 + (contrast - 1.0) * (1.0 - noon_w)

    out = pal[:]  # copy
    for i in range(256):
        r, g, b = pal[3 * i: 3 * i + 3]

        # Skip EXACT indices first (highest priority)
        if i in reserved_index_set:
            out[3 * i + 0], out[3 * i + 1], out[3 * i + 2] = r, g, b
            continue

        # Then skip by color (magenta + user light-keys)
        if (r, g, b) in reserved_color_set:
            out[3 * i + 0], out[3 * i + 1], out[3 * i + 2] = r, g, b
            continue

        nr, ng, nb = tint_rgb((r, g, b), params, sat_boost=sat_eff, contrast=contrast_eff)

        if glow is not None:
            gr, gg, gb = tint_rgb((r, g, b), glow, sat_boost=sat_eff, contrast=contrast_eff)
            keep = _cool_protection((r, g, b))
            nr = int(round(gr * (1.0 - keep) + nr * keep))
            ng = int(round(gg * (1.0 - keep) + ng * keep))
            nb = int(round(gb * (1.0 - keep) + nb * keep))

        if noon_w > 0.0:
            nr = int(round((1.0 - noon_w) * nr + noon_w * r))
            ng = int(round((1.0 - noon_w) * ng + noon_w * g))
            nb = int(round((1.0 - noon_w) * nb + noon_w * b))

        if noon_anchor:
            nr, ng, nb = cap_to_noon((nr, ng, nb), (r, g, b))

        nr, ng, nb = _nudge_if_reserved((nr, ng, nb), reserved_color_set, (r, g, b))

        out[3 * i + 0] = nr
        out[3 * i + 1] = ng
        out[3 * i + 2] = nb

    return out


# --------------------------- File ops ---------------------------

def copy_noon_to_label(noon_dir: Path, label_dir: Path) -> List[Path]:
    label_dir.mkdir(parents=True, exist_ok=True)
    copied: List[Path] = []
    for src in noon_dir.iterdir():
        if not src.is_file() or src.suffix.lower() != ".pcx":
            continue
        dst = label_dir / src.name
        shutil.copy2(src, dst)
        copied.append(dst)
    return copied


def snow_reference_sheets(folders: Sequence[Path]) -> List[Path]:
    """
    The noon sheets --snow-shading measures the snow on: every .pcx in the folders, a later
    folder's file replacing an earlier one of the same name (any case), as generate.sh builds a
    season's 1200 from Summer's and the season's own. Light annotations and templates are left out.
    """
    found: Dict[str, Path] = {}
    for folder in folders:
        for src in sorted(Path(folder).iterdir()):
            name = src.name.lower()
            if src.is_file() and name.endswith(".pcx") and not name.endswith("_lights.pcx") \
                    and "template" not in name:
                found[name] = src
    if not found:
        raise SystemExit(f"--snow-reference: no sheets in {', '.join(map(str, folders))}")
    return [found[k] for k in sorted(found)]


def label_to_hour_value(label: str) -> float:
    """Convert 'HHMM' or '2400' to hour value (fractional hours)."""
    if label == "2400":
        return 0.0
    h = int(label[:2])
    m = int(label[2:])
    return (h % 24) + (m / 60.0)


def process_time_label(
    label: str,
    base_dir: Path,
    noon_label: str,
    reserved_colors: Iterable[Tuple[int, int, int]],
    *,
    do_index_remap: bool,
    # look controls...
    warmth_scale: float,
    blue_scale: float,
    darkness_scale: float,
    desat_scale: float,
    sat_boost: float,
    contrast: float,
    sunrise_center: float,
    sunset_center: float,
    twilight_sigma: float,
    # noon neutral controls...
    noon_blend: float,
    noon_sigma: float,
    noon_window_start: float,
    noon_window_end: float,
    noon_window_soft: float,
    noon_anchor: bool = False,
    dawn_gold: float = 0.0,
    sunset_glow: float = 0.0,
    sunset_warmth: float = 1.0,
    snow_strength: float = 0.0,
    snow_gain: float = 1.0,
    snow_reference: Optional[Sequence[Path]] = None,
) -> None:
    noon_dir = base_dir / noon_label
    out_dir = base_dir / label
    hour_value = label_to_hour_value(label)

    copied_files = copy_noon_to_label(noon_dir, out_dir)

    tint_kw = dict(
        warmth_scale=warmth_scale, blue_scale=blue_scale, darkness_scale=darkness_scale,
        desat_scale=desat_scale, sat_boost=sat_boost, contrast=contrast,
        sunrise_center=sunrise_center, sunset_center=sunset_center, twilight_sigma=twilight_sigma,
        noon_blend=noon_blend, noon_sigma=noon_sigma, noon_window_start=noon_window_start,
        noon_window_end=noon_window_end, noon_window_soft=noon_window_soft,
        noon_anchor=noon_anchor, dawn_gold=dawn_gold, sunset_glow=sunset_glow,
        sunset_warmth=sunset_warmth,
    )

    # Snow shading (snow_shading.py) is for twilight: full at sunrise / sunset, gone by night.
    snow_k = snow_strength * max(_gauss(hour_value, sunrise_center, SNOW_TWILIGHT_SIGMA),
                                 _gauss(hour_value, sunset_center, SNOW_TWILIGHT_SIGMA))
    snow_ref = None
    if snow_k >= 0.05:          # ~3.7 h from sunrise / sunset; 22:00 and 02:00 stay untouched
        sheets = []
        for pcx_path in snow_reference_sheets(snow_reference) if snow_reference else copied_files:
            with Image.open(pcx_path) as im:
                if im.mode != "P":
                    continue
                pal = get_palette(im)
                sheets.append((pal, adjust_palette_for_time(pal, hour_value, reserved_colors, **tint_kw),
                               im.histogram()[:256]))
        snow_ref = snow_shading.Reference(sheets)

    for pcx_path in copied_files:
        with Image.open(pcx_path) as im:
            if im.mode != "P":
                im = im.convert("P")
            pal = get_palette(im)

            # Optional green→magenta pixel remap AND remove green from palette (set to black)
            if do_index_remap:
                im = remap_all_green_to_magenta_and_blacken_palette(im, pal)

            effective_reserved_colors: List[Tuple[int, int, int]] = list(reserved_colors)
            reserved_by_color_rgbs = set(effective_reserved_colors)

            # Initialize to empty for non-EntertainmentComplex files
            reserved_idx: Set[int] = set()

            # If this is an Entertainment Complex, protect EXACT pixels by duplicating indices
            if "EntertainmentComplex" in pcx_path.name and is_night_hour(24 if int(hour_value) == 0 else int(hour_value)):
                ranges = PROTECTED_RANGES_ENT_COMPLEX
                ranges = _bridge_small_gaps(ranges, PROTECTED_GAP_BRIDGE)
                reserved_idx = _protect_exact_pixels_by_index(
                    im, pal, ranges, reserved_by_color_rgbs=reserved_by_color_rgbs
                )

            new_pal = adjust_palette_for_time(
                pal, hour_value, effective_reserved_colors,
                reserved_indices=reserved_idx, **tint_kw,
            )

            if snow_ref is not None:
                skip = set(reserved_idx) | {254, 255} | {
                    i for i in range(256) if tuple(pal[3 * i: 3 * i + 3]) in reserved_by_color_rgbs}
                shaded = snow_shading.restore(pal, new_pal, snow_ref, snow_k, gain=snow_gain, skip=skip)
                for i in range(256):
                    c = tuple(shaded[3 * i: 3 * i + 3])
                    if c != tuple(new_pal[3 * i: 3 * i + 3]):
                        c = _nudge_if_reserved(c, reserved_by_color_rgbs, tuple(pal[3 * i: 3 * i + 3]))
                        new_pal[3 * i: 3 * i + 3] = list(c)

            set_palette(im, new_pal)
            im.save(pcx_path, format="PCX")


# --------------------------- Main ---------------------------

def main():
    p = argparse.ArgumentParser(description="Civ3 PCX day/night generator with variable time steps and noon-neutral zone.")
    p.add_argument("--data", required=True,
                   help="Parent folder containing the noon folder and sibling time folders (e.g., NightDay).")
    p.add_argument("--noon", default="1200",
                   help="Name of the noon folder (default: 1200).")
    p.add_argument("--only-hour", default=None,
                   help="Process only a single time label (e.g., 1900, 1930, or 2400).")
    p.add_argument("--step-minutes", type=int, default=60,
                   help="Time step in minutes; must divide 60 (e.g., 5,10,15,20,30,60). Default: 60.")

    p.add_argument("--light-key", action="append", default=[],
                   help="Reserved color that must not change. Repeatable. '#RRGGBB' or 'R,G,B'.")

    # Look/feel controls
    p.add_argument("--warmth", type=float, default=1.10,
                   help="Scale for sunrise/sunset warmth (1.0 = base).")
    p.add_argument("--blue", type=float, default=1.12,
                   help="Scale for night-time blue emphasis (1.0 = base).")
    p.add_argument("--darkness", type=float, default=1.08,
                   help="Scale for extra night darkening (1.0 = base).")
    p.add_argument("--desat", type=float, default=0.85,
                   help="Scale for dusk/night desaturation toward gray (lower = richer).")
    p.add_argument("--sat", type=float, default=1.05,
                   help="Global saturation multiplier after tint (1.0 = none).")
    p.add_argument("--contrast", type=float, default=1.03,
                   help="Global contrast multiplier around mid 128 (1.0 = none).")

    # Curve placement/width
    p.add_argument("--sunrise-center", type=float, default=6.0,
                   help="Hour center for sunrise warmth bump (0-23).")
    p.add_argument("--sunset-center", type=float, default=18.0,
                   help="Hour center for sunset warmth bump (0-23).")
    p.add_argument("--twilight-width", type=float, default=1.8,
                   help="Sigma for sunrise/sunset warmth spread (higher = broader).")

    # Noon-neutral zone controls
    p.add_argument("--noon-blend", type=float, default=1.0,
                   help="0..1 strength to blend toward base palette near 12:00 (0=off).")
    p.add_argument("--noon-sigma", type=float, default=1.1,
                   help="Gaussian width (hours) around 12:00 (larger = broader).")
    p.add_argument("--noon-window-start", type=float, default=10.0,
                   help="Start hour of the noon-like window (default 10.0).")
    p.add_argument("--noon-window-end", type=float, default=14.0,
                   help="End hour of the noon-like window (default 14.0).")
    p.add_argument("--noon-window-soft", type=float, default=0.7,
                   help="Soft edge (hours) for window ramps (0=hard).")
    p.add_argument("--noon-anchor", action="store_true",
                   help="Tint each hour relative to the model's own noon and cap every colour at its 1200 "
                        "brightness, so no hour is brighter than the 1200 source (off = C3X's look).")
    p.add_argument("--dawn-gold", type=float, default=0.0,
                   help="Strength of the golden light after sunrise, peaking an hour after --sunrise-center "
                        "(0 = off, so dawn mirrors dusk as in C3X; 1 = this repo's look).")
    p.add_argument("--sunset-glow", type=float, default=0.0,
                   help="Strength of the rose light before sunset, peaking an hour before --sunset-center "
                        "(0 = off, C3X's look; 1 = this repo's look).")
    p.add_argument("--snow-shading", type=float, default=0.0,
                   help="0..1: at twilight, give snow back the share of its noon shading that the hour's "
                        "tint took away (snow_shading.py). Full at sunrise / sunset, gone by night. 0 = off.")
    p.add_argument("--snow-reference", type=Path, nargs="+", metavar="DIR",
                   help="With --snow-shading: the noon folders to measure the snow on (a later folder's "
                        "sheet replaces an earlier one of the same name). Give every set of a season the "
                        "same folders, so a colour shades the same way in all of them. Default: the "
                        "sheets being processed.")
    p.add_argument("--snow-gain", type=float, default=1.0,
                   help="With --snow-shading: the shading to aim for, as a share of noon's (1 = noon's).")
    p.add_argument("--sunset-warmth", type=float, default=1.0,
                   help="Scale for the evening half of the --warmth bump: below 1 the hours after noon "
                        "go less red toward sunset; the morning is unchanged (1 = as before).")

    # Index remap control
    g = p.add_mutually_exclusive_group()
    g.add_argument("--keep-green-index", action="store_true",
                   help="Do NOT remap green pixels to magenta; also do NOT remove #00FF00 from the palette.")
    g.add_argument("--map-green-index", dest="map_green_index", action="store_true",
                   help="Force remap green pixels to magenta and replace any #00FF00 palette entries with black (default behavior).")

    args = p.parse_args()

    base_dir = Path(args.data).expanduser().resolve()
    noon_dir = base_dir / args.noon
    if not noon_dir.is_dir():
        raise SystemExit(f"Noon folder not found: {noon_dir}")

    # Reserved colors:
    # - Magenta is kept stable
    # - Green is NOT reserved anymore because we remove it from the palette when remapping is enabled
    reserved: List[Tuple[int, int, int]] = [(255, 0, 255)]
    for s in args.light_key:
        reserved.append(parse_rgb(s))

    # Determine remap behavior (default ON)
    do_index_remap = not args.keep_green_index or args.map_green_index

    labels = [lbl for lbl in time_labels(args.step_minutes) if lbl != args.noon]

    # only-hour (accept 0000 -> 2400)
    if args.only_hour:
        only = "2400" if args.only_hour == "0000" else args.only_hour
        if only == args.noon:
            print(f"--only-hour {only} is the noon source; nothing to do.")
            return
        if only not in labels:
            raise SystemExit(f"--only-hour must be one of: {', '.join(labels)}")
        labels = [only]

    print(f"Base: {base_dir}")
    print(f"Noon source: {noon_dir}")
    print(f"Time step: {args.step_minutes} minutes")
    print(f"Green pixels→magenta + remove #00FF00 from palette: {'ON' if do_index_remap else 'OFF'}")
    print(f"Noon anchor: {'ON' if args.noon_anchor else 'OFF'}")
    print(f"Dawn gold: {args.dawn_gold:g}   Sunset glow: {args.sunset_glow:g}   Sunset warmth: {args.sunset_warmth:g}"
          f"   Snow shading: {args.snow_shading:g} (gain {args.snow_gain:g})")
    print(f"Generating labels: {', '.join(labels)}")

    for lbl in labels:
        print(f"  -> Generating {lbl} ...")
        process_time_label(
            lbl, base_dir, args.noon, reserved,
            do_index_remap=do_index_remap,
            warmth_scale=args.warmth,
            blue_scale=args.blue,
            darkness_scale=args.darkness,
            desat_scale=args.desat,
            sat_boost=args.sat,
            contrast=args.contrast,
            sunrise_center=args.sunrise_center,
            sunset_center=args.sunset_center,
            twilight_sigma=args.twilight_width,
            noon_blend=args.noon_blend,
            noon_sigma=args.noon_sigma,
            noon_window_start=args.noon_window_start,
            noon_window_end=args.noon_window_end,
            noon_window_soft=args.noon_window_soft,
            noon_anchor=args.noon_anchor,
            dawn_gold=args.dawn_gold,
            sunset_glow=args.sunset_glow,
            sunset_warmth=args.sunset_warmth,
            snow_strength=args.snow_shading,
            snow_gain=args.snow_gain,
            snow_reference=args.snow_reference,
        )

    print("Done.")


if __name__ == "__main__":
    main()
