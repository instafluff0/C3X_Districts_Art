#!/usr/bin/env bash
# Sandbox replica of DayNight/generate.sh process_art_set for one season/hour.
# usage: dryrun.sh <season_dir_in_sandbox> <hour>
set -euo pipefail
S="$(cd "$(dirname "$0")" && pwd)"
DNS="${DNS:-$S/..}"   # or point DNS at C3X's own DayNight scripts
PY="${PY:-python3}"; export PYTHONDONTWRITEBYTECODE=1
data_dir="$1"; ONLY_HOUR="$2"; NOON_SUBFOLDER=1200
eval "$(sed -n '/^WARMTH=/,/^BLEND_MODE=/p' "$DNS/generate.sh")"
eval "$(sed -n '/^LIGHT_KEYS=(/,/^)/p' "$DNS/generate.sh")"
eval "$(sed -n '/^LIGHT_STYLES=(/,/^)/p' "$DNS/generate.sh")"
LK_ARGS=(); for c in "${LIGHT_KEYS[@]}"; do LK_ARGS+=( --light-key "$c" ); done
STYLE_ARGS=(); for s in "${LIGHT_STYLES[@]}"; do STYLE_ARGS+=( --light-style "$s" ); done
NA_ARGS=(); [[ "${NOON_ANCHOR:-no}" == yes ]] && NA_ARGS=( --noon-anchor )   # unset with an older DNS
GL_ARGS=(); [[ "${DAWN_GOLD:-0}" != 0 ]] && GL_ARGS+=( --dawn-gold "$DAWN_GOLD" )   # likewise
[[ "${SUNSET_GLOW:-0}" != 0 ]] && GL_ARGS+=( --sunset-glow "$SUNSET_GLOW" )
mkdir -p "$data_dir/$ONLY_HOUR"
find "$data_dir/$NOON_SUBFOLDER" -maxdepth 1 -type f -iname '*_lights.pcx' -delete || true
shopt -s nocaseglob; cp "$data_dir/Annotations"/*_lights.pcx "$data_dir/$NOON_SUBFOLDER"; shopt -u nocaseglob
"$PY" "$DNS/civ3_day_night.py" --data "$data_dir" --noon 1200 --warmth "$WARMTH" --blue "$BLUE" --darkness "$DARKNESS" \
  --desat "$DESAT" --sat "$SAT" --contrast "$CONTRAST" --sunrise-center "$SUNRISE_CENTER" --sunset-center "$SUNSET_CENTER" \
  --twilight-width "$TWILIGHT_WIDTH" --noon-blend "$NOON_BLEND" --noon-sigma "$NOON_SIGMA" "${LK_ARGS[@]}" ${NA_ARGS[@]+"${NA_ARGS[@]}"} ${GL_ARGS[@]+"${GL_ARGS[@]}"} --only-hour "$ONLY_HOUR"
"$PY" "$DNS/civ3_city_lights.py" --data "$data_dir" --noon 1200 "${LK_ARGS[@]}" "${STYLE_ARGS[@]}" \
  --core-color "$CORE_COLOR" --glow-color "$GLOW_COLOR" --core-radius "$CORE_RADIUS" --halo-radius "$HALO_RADIUS" \
  --core-gain "$CORE_GAIN" --halo-gain "$HALO_GAIN" --highlight-gain "$HIGHLIGHT_GAIN" --size-boost "$SIZE_BOOST" \
  --size-radius "$SIZE_RADIUS" --size-gamma "$SIZE_GAMMA" --clip-interior "$CLIP_INTERIOR" --clip-erode "$CLIP_ERODE" \
  --halo-sep "$HALO_SEP" --halo-gamma "$HALO_GAMMA" --blend-mode "$BLEND_MODE" --only-hour "$ONLY_HOUR" | tail -3
"$PY" "$DNS/civ3_postprocess_pixels.py" --data "$data_dir" --noon 1200 --remove-all-green --only-hour "$ONLY_HOUR" | tail -2
find "$data_dir/$ONLY_HOUR" -type f -iname '*_lights.pcx' -delete || true
find "$data_dir/$NOON_SUBFOLDER" -type f -iname '*_lights.pcx' -delete || true
