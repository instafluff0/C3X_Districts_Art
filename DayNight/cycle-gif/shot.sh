#!/usr/bin/env bash
# shot.sh <clone> <hour 0-23> <season> <out.ppm> [seconds]
#
# Loads $GIF_SAVE in a clone of the game at that hour and season, headless, and saves a 1024x768
# screenshot. Hour 0 is midnight (the 2400 folder). The clone's own config and save are
# rewritten for each shot; the real game folder is only read.
set -euo pipefail
source "$(dirname "$0")/env.sh"
CL=$1 H=$2 S=$3 OUT=$4 PLAY=${5:-$GIF_PLAY}

# Pin the hour and season, and turn off C3X's tile animations (falling snow, animals) so that
# nothing but units can move between frames.
C3X=$(basename "$(dirname "$(ls "$CL"/Conquests/*/default.c3x_config.ini | head -1)")")
CUSTOM="$CIV3_GAME/Conquests/$C3X/custom.c3x_config.ini"
{ if [ -f "$CUSTOM" ]; then
    sed -E '/^(enable_custom_animations|day_night_cycle_mode|pinned_hour_for_day_night_cycle|seasonal_cycle_mode|pinned_season_for_seasonal_cycle|enabled_seasons)[[:space:]]*=/d' "$CUSTOM"
  fi
  printf '\nenable_custom_animations = false\n'
  printf 'day_night_cycle_mode = specified\npinned_hour_for_day_night_cycle = %s\n' "$H"
  printf 'seasonal_cycle_mode = specified\npinned_season_for_seasonal_cycle = %s\n' "$S"
  printf 'enabled_seasons = [ summer fall winter spring ]\n'
} > "$CL/Conquests/$C3X/custom.c3x_config.ini"

# The save's own hour and season win over the config on load, so set them there too, and make
# it the save the game loads as the latest one.
"$PY" "$HERE/savecycle.py" "$CIV3_GAME/Conquests/Saves/$GIF_SAVE" "$CL/Conquests/Saves/$GIF_SAVE" "$H" "$S"
NAME="${GIF_SAVE%.*}" perl -pi -e 's/^(Latest Save=.*\\)[^\\\r\n]*/$1$ENV{NAME}/' "$CL/Conquests/conquests.ini"

# Main menu: Load Game, OK on the latest save, wait for the turn to start, then $GIF_KEYS.
rm -f "$OUT"
cd "$CIV3_RECOMP"
./build-macos/civ3 --run --headless --mute --watchdog 120 --play "$PLAY" --game "$CL" \
  --work "$CIV3_RECOMP/work" --exe "$CIV3_RECOMP/work/Civ3Conquests.exe" --shot "$OUT" \
  --move 240,425@1 --open 240,425@2 --click 621,557@10 --wait turn@11 $GIF_KEYS \
  > "${OUT%.ppm}.log" 2>&1 || true     # the runner ends through its watchdog, with a nonzero code
[ -s "$OUT" ] || { echo "no shot for $S $H: see ${OUT%.ppm}.log" >&2; exit 1; }
