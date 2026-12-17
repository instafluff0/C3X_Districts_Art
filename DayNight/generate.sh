#!/usr/bin/env bash
# Builds the day/night and seasonal art that players install: all 24 hours of every season, for
# the terrain and city sheets (Art/DayNight) and the districts (Art/Districts).
# Based on C3X's DayNight/generate.sh (C3X 52aaac6); README.md says what changed.
#
#   bash generate.sh                                  every season and hour, checked and zipped
#   SEASONS=Winter ONLY_HOUR=0300 bash generate.sh    one season and one hour, while tuning
#
# It reads ../Art and never writes there. Everything it makes goes in ../dist (git-ignored):
#   dist/DayNight/<Season>/<hour>/   dist/Districts/<Season>/<hour>/   what players copy into C3X's Art/
#   dist/C3X-DayNight-Seasons-<version>.zip                            after a full build
#
# Settings it takes from the environment:
#   SEASONS      seasons to build (default all four)        ONLY_HOUR    one hour, e.g. 0300
#   NOON_ANCHOR  yes (default) or no, see below             ZIP          no = skip the zip
#   DAWN_GOLD    golden light after sunrise (default 1.0)   SUNSET_GLOW  rose light before sunset (1.0)
#   SUNSET_WARMTH  the evening half of WARMTH (1.0)         WINTER_EVENING  Winter's share of both (0.6)
#   WINTER_SNOW_SHADING  snow shading kept at twilight (1)  WINTER_SNOW_GAIN  how much (1.0 = noon's)
#   PY           Python to use (default .venv/bin/python here if it exists, else python3)
#   SOURCE_DIR   default ../Art                             OUT_DIR      default ../dist

set -euo pipefail

### === CONFIG ===
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
if [[ -z "${PY:-}" ]]; then
  if [[ -x "$SCRIPT_DIR/.venv/bin/python" ]]; then PY="$SCRIPT_DIR/.venv/bin/python"; else PY=python3; fi
fi

SOURCE_DIR="$(cd "${SOURCE_DIR:-$REPO_DIR/Art}" && pwd)"
OUT_DIR="${OUT_DIR:-$REPO_DIR/dist}"
OUT_DIR="$(cd "$(dirname "$OUT_DIR")" && pwd)/$(basename "$OUT_DIR")"
case "$OUT_DIR/" in
  "$SOURCE_DIR"/*|"$REPO_DIR/Art-dev/"*)
    echo "Refusing to build into $OUT_DIR: the output must be outside Art and Art-dev." >&2
    exit 1 ;;
esac

ALL_SEASONS="Summer Fall Winter Spring"   # C3X's season folder names
SEASONS="${SEASONS:-$ALL_SEASONS}"
NOON_SUBFOLDER="1200"
ONLY_HOUR="${ONLY_HOUR:-}"   # e.g. ONLY_HOUR=0300; empty processes all hours
BASE_SEASON="Summer"         # a season's missing sheets and annotations come from here
ZIP="${ZIP:-yes}"

# ---- Day/Night settings ----
WARMTH=1.7            # Scale for sunrise/sunset warmth (1.0 = base)
BLUE=1.6              # Scale for night-time blue emphasis (1.0 = base)
DARKNESS=3.0          # Scale for extra night darkening (1.0 = base)
DESAT=0.8             # Scale for dusk/night desaturation toward gray (lower = richer)
SAT=1.1               # Global saturation multiplier after tint (1.0 = none)
CONTRAST=1.08         # Global contrast multiplier around mid 128 (1.0 = none)
SUNRISE_CENTER=6.0    # Hour center for sunrise warmth bump (0-23)
SUNSET_CENTER=18.0    # Hour center for sunset warmth bump (0-23)
TWILIGHT_WIDTH=2.6    # Sigma for sunrise/sunset warmth spread (higher = broader)
NOON_BLEND=0.5        # 0..1 strength to blend toward base palette near 12:00 (0=off)
NOON_SIGMA=1.0        # Gaussian width (hours) around 12:00 (larger = broader)
NOON_ANCHOR="${NOON_ANCHOR:-yes}"  # 'yes' = tint relative to noon, so no hour is brighter than 1200; 'no' = C3X's look
DAWN_GOLD="${DAWN_GOLD:-1.0}"      # golden light peaking an hour after SUNRISE_CENTER (0 = off: dawn mirrors dusk, as in C3X)
SUNSET_GLOW="${SUNSET_GLOW:-1.0}"  # rose light peaking an hour before SUNSET_CENTER (0 = off, as in C3X)
SUNSET_WARMTH="${SUNSET_WARMTH:-1.0}"  # scales the evening half of the WARMTH bump; mornings are unchanged
# Winter's evening is less red: snow shows the light's colour at full strength, so the red that
# reads as sunset on grass turns a snowfield pink. WINTER_EVENING scales Winter's SUNSET_GLOW and
# the evening half of its warmth (1 = as the other seasons; 0.6 turns 17:00 lavender-pink).
WINTER_EVENING="${WINTER_EVENING:-0.6}"
WINTER_SUNSET_GLOW="$(awk "BEGIN { print $SUNSET_GLOW * $WINTER_EVENING }")"
WINTER_SUNSET_WARMTH="$(awk "BEGIN { print $SUNSET_WARMTH * $WINTER_EVENING }")"
# Winter only: give snow back the shading the twilight tint flattens (snow_shading.py), full at
# 06:00 and 18:00 and gone by night. It measures the snow on Winter's terrain noon sheets, the
# same for every set, so a colour shades the same way on the terrain and on the districts.
WINTER_SNOW_SHADING="${WINTER_SNOW_SHADING:-1}"   # 0..1, 0 = off
WINTER_SNOW_GAIN="${WINTER_SNOW_GAIN:-1.0}"       # the shading to aim for, 1 = noon's
SNOW_SHADING=0 SNOW_GAIN=1.0                      # the other seasons

# Examples
#   --warmth 1.05 --blue 1.25 --darkness 1.15 --desat 0.9  --sat 1.02 --contrast 1.04   # Moody, cooler nights
#   --warmth 1.3  --blue 1.05 --darkness 1.05 --desat 0.8  --sat 1.08 --contrast 1.04   # Warm, cinematic evenings
#   --warmth 1.1  --blue 1.12 --darkness 1.08 --desat 0.85 --sat 1.05 --contrast 1.03   # Balanced
#   --warmth 1.2  --blue 1.1  --darkness 1.05 --desat 0.7  --sat 1.1  --contrast 1.0    # Soft, painted look
#   --warmth 1.15 --blue 1.2  --darkness 1.12 --desat 0.85 --sat 1.0  --contrast 1.08   # Crisp, high contrast nights

# Light keys are the annotation colors used to indicate where lights should be at night.
# Each has a different configuration (LIGHT_STYLES, below). The light annotations are in
# /1200/*_light.pcx files.
LIGHT_KEYS=(
  # Main colors
  "#F6915E" # Orange
  "#FEF500" # Yellow

  # Supporting colors, mostly on modern buildings
  "#00feff" # Teal
  "#E4080A" # Red
  "#BD15D0" # Purple
  "#2D9C01" # Green
  "#FF25C8" # Pink
  "#0A02EB" # Blue
  "#8262ED" # Indigo
)

LIGHT_STYLES=(
  # Orange - softer, ambient lighting
  "key=#F6915E; core=#ff8a20; glow=#dc6a00; core_gain=1.0; highlight_gain=0.0; size_radius=1.5; size_boost=0.05; halo_gain=6.0; halo_radius=1.0; core_radius=0.5; halo_gamma=1.5; size_gamma=0.1;"

  # Yellow - intense, bright, focused lighting
  "key=#FEF500; core=#ff8a20; glow=#dc6a00; core_gain=2.5; highlight_gain=1.0; size_radius=6.5; size_boost=1.5; halo_gain=20.0; halo_radius=0.1; core_radius=1.1; halo_gamma=1.3; size_gamma=0.75;"

  # Red - mostly modern building tops, individual pixels
  "key=#E4080A; core=#E4080A; glow=#E4080A; core_gain=1.0; highlight_gain=0.0; size_radius=0.5; size_boost=0.0; halo_gain=6.0; halo_radius=1.0; core_radius=0.5; halo_gamma=0.9; size_gamma=0.0; blend_mode=add;"
  
  # Teal
  "key=#00feff; core=#00feff; glow=#00feff; core_gain=0.6; highlight_gain=0.0; size_radius=0.9; size_boost=0.3; halo_gain=8.0; halo_radius=0.1; core_radius=0.5; halo_gamma=1.5; size_gamma=0.1;"

  # Purple
  "key=#BD15D0; core=#BD15D0; glow=#BD15D0; core_gain=0.6; highlight_gain=0.0; size_radius=0.9; size_boost=0.3; halo_gain=8.0; halo_radius=0.1; core_radius=0.5; halo_gamma=1.5; size_gamma=0.1;"

  # Green
  "key=#2D9C01; core=#2D9C01; glow=#2D9C01; core_gain=0.6; highlight_gain=0.0; size_radius=0.9; size_boost=0.3; halo_gain=8.0; halo_radius=0.1; core_radius=0.5; halo_gamma=1.5; size_gamma=0.1;"

  # Pink
  "key=#FF25C8; core=#FF25C8; glow=#FF25C8; core_gain=0.6; highlight_gain=0.0; size_radius=0.9; size_boost=0.3; halo_gain=8.0; halo_radius=0.1; core_radius=0.5; halo_gamma=1.5; size_gamma=0.1;"

  # Blue
  "key=#0A02EB; core=#0A02EB; glow=#0A02EB; core_gain=0.2; highlight_gain=0.0; size_radius=0.9; size_boost=0.3; halo_gain=8.0; halo_radius=0.1; core_radius=0.5; halo_gamma=1.5; size_gamma=0.1;"

  # Indigo
  "key=#8262ED; core=#7521DC; glow=#7521DC; core_gain=0.2; highlight_gain=0.0; size_radius=0.9; size_boost=0.3; halo_gain=8.0; halo_radius=0.1; core_radius=0.5; halo_gamma=1.5; size_gamma=0.1;"
)

# ---- City Lights settings ----
CORE_COLOR="#ff8a20"  # Tint color for the bright core (e.g., '#fff87a' for warm yellow)
GLOW_COLOR="#dc6a00"  # Tint color for the outer halo (e.g., '#ff8a20' for orange)
CORE_RADIUS=1.1       # Gaussian blur radius (pixels) of the bright core. Higher = wider/softer core
CORE_GAIN=2.5         # Intensity multiplier for the core alpha (brightness/opacity of the center)
HALO_RADIUS=13        # Gaussian blur radius (pixels) of the outer halo. Higher = glow spreads further outward
HALO_GAIN=20.0        # Intensity multiplier for the halo alpha (strength of the outer glow)
HALO_SEP=0.75         # 0..1: subtracts a fraction of the core from the halo. 0 = seamless merge; 1 = distinct outer ring
HALO_GAMMA=1.3        # Gamma on the halo-only mask. >1 pushes energy outward (softer tail); <1 concentrates near source
HIGHLIGHT_GAIN=0.5    # Extra white highlight added from the core mask (0..~1 typical). Higher = hotter specular highlight
SIZE_BOOST=1.7        # How much cluster size increases intensity (0 disables). Higher = large groups pop more
SIZE_RADIUS=6.5       # Neighborhood radius (pixels) when measuring cluster size. Higher = smoother/broader size effect
SIZE_GAMMA=0.75       # Gamma on the size map. <1 emphasizes medium clusters; >1 favors only the largest clusters
CLIP_INTERIOR="yes"   # If 'yes', lights only affect non-transparent interior (avoids glow on MAGENTA/GREEN). Recommended: yes.
CLIP_ERODE=0          # Erode the interior mask by N pixels. Higher = more conservative (keeps glow off edges)
BLEND_MODE="screen"   # How layers combine. 'screen' (default) is safer; 'add' is punchier but can clip highlights

# Notes:
#   • Increase --halo-radius and --halo-gain for a bigger, softer glow.
#   • If you see a dark ring between core/halo, reduce --halo-sep or increase --halo-gamma.
#   • 'screen' blend is safer for colors; 'add' is punchier but can clip highlights."

### === BUILD ARGS ===
LK_ARGS=()
for c in "${LIGHT_KEYS[@]}"; do LK_ARGS+=( --light-key "$c" ); done

STYLE_ARGS=()
for s in "${LIGHT_STYLES[@]}"; do STYLE_ARGS+=( --light-style "$s" ); done

process_art_set() {
  local data_dir="$1"
  local annotation_dir="$2"

  if [[ ! -d "$data_dir" ]]; then
    echo "Skipping missing data directory: $data_dir" >&2
    return
  fi
  if [[ ! -d "$annotation_dir" ]]; then
    echo "Skipping missing annotation directory: $annotation_dir" >&2
    return
  fi

  echo "Processing art set in $data_dir"

  mkdir -p "$data_dir/$NOON_SUBFOLDER"
  find "$data_dir/$NOON_SUBFOLDER" -maxdepth 1 -type f -iname '*_lights.pcx' -delete || true

  shopt -s nullglob
  shopt -s nocaseglob
  local -a annotation_files=("$annotation_dir"/*_lights.pcx)
  shopt -u nocaseglob
  shopt -u nullglob
  if (( ${#annotation_files[@]} == 0 )); then
    echo "No annotation files found in $annotation_dir" >&2
  else
    cp "${annotation_files[@]}" "$data_dir/$NOON_SUBFOLDER"
  fi

  local -a dn_args=(
    --data "$data_dir"
    --noon "$NOON_SUBFOLDER"
    --warmth "$WARMTH"
    --blue "$BLUE"
    --darkness "$DARKNESS"
    --desat "$DESAT"
    --sat "$SAT"
    --contrast "$CONTRAST"
    --sunrise-center "$SUNRISE_CENTER"
    --sunset-center "$SUNSET_CENTER"
    --twilight-width "$TWILIGHT_WIDTH"
    --noon-blend "$NOON_BLEND"
    --noon-sigma "$NOON_SIGMA"
    --dawn-gold "$DAWN_GOLD"
    --sunset-glow "$SUNSET_GLOW"
    --sunset-warmth "$SUNSET_WARMTH"
    --snow-shading "$SNOW_SHADING"
    --snow-gain "$SNOW_GAIN"
    "${LK_ARGS[@]}"
  )
  if [[ "$NOON_ANCHOR" == "yes" ]]; then
    dn_args+=( --noon-anchor )
  fi
  if [[ "$SNOW_SHADING" != 0 ]]; then
    dn_args+=( --snow-reference "${SNOW_REFERENCE[@]}" )
  fi

  local -a cl_args=(
    --data "$data_dir" --noon "$NOON_SUBFOLDER"
    "${LK_ARGS[@]}" "${STYLE_ARGS[@]}"
    --core-color "$CORE_COLOR" --glow-color "$GLOW_COLOR"
    --core-radius "$CORE_RADIUS" --halo-radius "$HALO_RADIUS"
    --core-gain "$CORE_GAIN" --halo-gain "$HALO_GAIN"
    --highlight-gain "$HIGHLIGHT_GAIN"
    --size-boost "$SIZE_BOOST" --size-radius "$SIZE_RADIUS" --size-gamma "$SIZE_GAMMA"
    --clip-interior "$CLIP_INTERIOR" --clip-erode "$CLIP_ERODE"
    --halo-sep "$HALO_SEP" --halo-gamma "$HALO_GAMMA"
    --blend-mode "$BLEND_MODE"
  )

  local -a pp_args=(
    --data "$data_dir"
    --noon "$NOON_SUBFOLDER"
    --verbose
    --remove-all-green
  )

  if [[ -n "${ONLY_HOUR}" ]]; then
    dn_args+=( --only-hour "$ONLY_HOUR" )
    cl_args+=( --only-hour "$ONLY_HOUR" )
    pp_args+=( --only-hour "$ONLY_HOUR" )
  fi

  "$PY" "$SCRIPT_DIR/civ3_day_night.py" "${dn_args[@]}"
  "$PY" "$SCRIPT_DIR/civ3_city_lights.py" "${cl_args[@]}"
  "$PY" "$SCRIPT_DIR/civ3_postprocess_pixels.py" "${pp_args[@]}"

  ### === CLEANUP: remove *_lights.pcx from hour subfolders (excluding annotation dir) ===
  # If ONLY_HOUR is set, restrict cleanup to that single folder & noon folder; otherwise clean all 4-digit hour folders.
  if [[ -n "${ONLY_HOUR}" ]]; then
    # Only the specified hour
    if [[ -d "$data_dir/$ONLY_HOUR" ]]; then
      find "$data_dir/$ONLY_HOUR" -type f -iname '*_lights.pcx' -delete || true
    fi
    # Also clean the noon folder
    if [[ -d "$data_dir/$NOON_SUBFOLDER" ]]; then
      find "$data_dir/$NOON_SUBFOLDER" -type f -iname '*_lights.pcx' -delete || true
    fi
  else
    # All hour-named subfolders under data_dir (e.g., 0000, 0100, ..., 2400)
    # Do not touch the external $annotation_dir.
    while IFS= read -r -d '' hour_dir; do
      find "${hour_dir}" -type f -iname '*_lights.pcx' -delete || true
    done < <(find "$data_dir" -mindepth 1 -maxdepth 1 -type d -name '[0-9][0-9][0-9][0-9]' -print0)
  fi
}

ensure_hour_folders() {
  local season_dir="$1"
  local hour
  local hour_folder
  for hour in {1..24}; do
    printf -v hour_folder "%02d00" "$hour"
    mkdir -p "$season_dir/$hour_folder"
  done
}

# copy_pcx <from> <to> sheets|lights
# Copies the sheets (or only the *_lights.pcx annotations) from one folder into another. A file
# already there under any letter case of the same name is replaced, so a season's own sheet always
# wins over Summer's. The artists' templates (_template.PCX and the like) are left out: the game
# doesn't load them, and _template_natural_wonders.pcx isn't even an 8-bit sheet.
copy_pcx() {
  local from="$1" to="$2" kind="$3" src name existing
  [[ -d "$from" ]] || return 0
  mkdir -p "$to"
  shopt -s nullglob nocaseglob nocasematch
  for src in "$from"/*.pcx; do
    name="${src##*/}"
    [[ "$name" == *template* ]] && continue
    if [[ "$name" == *_lights.pcx ]]; then
      [[ "$kind" == lights ]] || continue
    else
      [[ "$kind" == sheets ]] || continue
    fi
    for existing in "$to"/*; do
      [[ "${existing##*/}" == "$name" ]] && rm -f "$existing"
    done
    cp -p "$src" "$to/$name"
  done
  shopt -u nullglob nocaseglob nocasematch
}

# build_season <DayNight|Districts> <season>
# Puts Summer's 1200 sheets and then the season's own into dist/<kind>/<season>/1200, gathers the
# light annotations the same way, and makes the hours.
build_season() {
  local kind="$1" season="$2"
  local src="$SOURCE_DIR/$kind" out="$OUT_DIR/$kind/$season" ann="$WORK_DIR/$kind/$season"
  echo "=== $kind/$season"
  [[ -n "$ONLY_HOUR" ]] || rm -rf "$out"
  rm -rf "$out/$NOON_SUBFOLDER"
  copy_pcx "$src/$BASE_SEASON/$NOON_SUBFOLDER" "$out/$NOON_SUBFOLDER" sheets
  copy_pcx "$src/$season/$NOON_SUBFOLDER" "$out/$NOON_SUBFOLDER" sheets
  copy_pcx "$src/$BASE_SEASON/Annotations" "$ann" lights
  copy_pcx "$src/$season/Annotations" "$ann" lights
  ensure_hour_folders "$out"
  # Locals shadow the globals inside process_art_set, for this season only.
  local SUNSET_GLOW="$SUNSET_GLOW" SUNSET_WARMTH="$SUNSET_WARMTH" SNOW_SHADING="$SNOW_SHADING" SNOW_GAIN="$SNOW_GAIN"
  local -a SNOW_REFERENCE=( "$SOURCE_DIR/DayNight/$BASE_SEASON/$NOON_SUBFOLDER" "$SOURCE_DIR/DayNight/$season/$NOON_SUBFOLDER" )
  if [[ "$season" == Winter ]]; then
    SUNSET_GLOW="$WINTER_SUNSET_GLOW" SUNSET_WARMTH="$WINTER_SUNSET_WARMTH"
    SNOW_SHADING="$WINTER_SNOW_SHADING" SNOW_GAIN="$WINTER_SNOW_GAIN"
  fi
  process_art_set "$out" "$ann"
}

# The snowy Winter cities and districts come from winter-art/, which also normalizes their hours:
# palette 254 = #00FF00, 255 = #FF00FF and the 1200 file's header, with every pixel unchanged.
# NaturalWonders.pcx in Art/Districts/Winter is separate, earlier art that winter-art leaves alone.
normalize_winter() {
  local -a hour_args=() sheets=()
  local f n
  [[ -n "$ONLY_HOUR" ]] && hour_args=( --only-hour "$ONLY_HOUR" )
  echo "=== Normalizing the Winter cities and districts"
  "$PY" "$SCRIPT_DIR/winter-art/normalize_hours.py" "$OUT_DIR/DayNight/Winter" ${hour_args[@]+"${hour_args[@]}"}
  shopt -s nullglob nocaseglob
  for f in "$SOURCE_DIR/Districts/Winter/$NOON_SUBFOLDER"/*.pcx; do
    n="${f##*/}"; n="${n%.*}"
    [[ "$n" == NaturalWonders ]] || sheets+=( "$n" )
  done
  shopt -u nullglob nocaseglob
  "$PY" "$SCRIPT_DIR/winter-art/dnormalize.py" "$OUT_DIR/Districts/Winter" ${hour_args[@]+"${hour_args[@]}"} "${sheets[@]}"
}

make_zip() {
  local version name
  version="$(git -C "$REPO_DIR" describe --tags --match 'release-*' --always --dirty 2>/dev/null || date +%Y%m%d)"
  name="C3X-DayNight-Seasons-$version.zip"
  cp "$SCRIPT_DIR/release_readme.txt" "$OUT_DIR/README.txt"
  rm -f "$OUT_DIR/$name"
  (cd "$OUT_DIR" && zip -q -r -X "$name" DayNight Districts README.txt -x '*.DS_Store')
  echo "Release: $OUT_DIR/$name ($(du -h "$OUT_DIR/$name" | cut -f1))"
  case "$version" in *-dirty) echo "Note: built with uncommitted changes, so this exact zip can't be rebuilt from git." ;; esac
}

### === BUILD ===
for s in $SEASONS; do
  case " $ALL_SEASONS " in *" $s "*) ;; *) echo "Unknown season '$s' (use: $ALL_SEASONS)" >&2; exit 1 ;; esac
done

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT
mkdir -p "$OUT_DIR"
if [[ -z "$ONLY_HOUR" && "$SEASONS" == "$ALL_SEASONS" ]]; then
  rm -rf "$OUT_DIR/DayNight" "$OUT_DIR/Districts"   # a full build starts clean
fi

for kind in DayNight Districts; do
  copy_pcx "$SOURCE_DIR/$kind" "$OUT_DIR/$kind" sheets   # e.g. the district buttons and icons
  for season in $SEASONS; do
    build_season "$kind" "$season"
  done
done
case " $SEASONS " in *" Winter "*) normalize_winter ;; esac

if [[ -z "$ONLY_HOUR" && "$SEASONS" == "$ALL_SEASONS" ]]; then
  "$PY" "$SCRIPT_DIR/check_release.py" "$OUT_DIR"
  [[ "$ZIP" == no ]] || make_zip
else
  echo "Built $SEASONS${ONLY_HOUR:+, hour $ONLY_HOUR} in $OUT_DIR. Only a full build is checked and zipped."
fi
