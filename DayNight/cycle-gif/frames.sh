#!/usr/bin/env bash
# frames.sh: the 96 frames (24 hours x 4 seasons) into $GIF_WORK/frames, $GIF_WORKERS games at
# a time, each in its own clone of the game. Frames already there are kept, so a rerun only fills
# gaps: delete frames/ to start over, and clones/ after the game's art or config changes.
set -uo pipefail
source "$(dirname "$0")/env.sh"
mkdir -p "$GIF_WORK/frames" "$GIF_WORK/clones"

# Frames only fit together if they come from the same save and keys: refuse to mix.
SOURCE="save $GIF_SAVE $(shasum -a 256 "$CIV3_GAME/Conquests/Saves/$GIF_SAVE" | cut -d' ' -f1), keys $GIF_KEYS, play $GIF_PLAY"
STAMP="$GIF_WORK/frames/source.txt"
if [ ! -f "$STAMP" ]; then
  echo "$SOURCE" > "$STAMP"
elif [ "$(cat "$STAMP")" != "$SOURCE" ]; then
  echo "The frames in $GIF_WORK/frames came from another save or other settings:" >&2
  echo "  $(cat "$STAMP")" >&2
  echo "Delete that folder to take new ones." >&2
  exit 1
fi

for ((w = 0; w < GIF_WORKERS; w++)); do
  # An APFS clone: a few seconds, and no disk space until a file changes.
  [ -e "$GIF_WORK/clones/w$w" ] || /bin/cp -cR "$CIV3_GAME" "$GIF_WORK/clones/w$w" || exit 1
done
jobs=()
for s in summer fall winter spring; do for h in $(seq 0 23); do jobs+=("$s $h"); done; done
for ((w = 0; w < GIF_WORKERS; w++)); do
  ( for ((i = w; i < ${#jobs[@]}; i += GIF_WORKERS)); do
      set -- ${jobs[$i]}
      out="$GIF_WORK/frames/$1_$(printf %02d "$2").ppm"
      [ -s "$out" ] && continue
      "$HERE/shot.sh" "$GIF_WORK/clones/w$w" "$2" "$1" "$out" || echo "failed: $1 $2"
    done ) &
done
wait
echo "$(ls "$GIF_WORK"/frames/*.ppm 2>/dev/null | wc -l | tr -d ' ') of 96 frames in $GIF_WORK/frames"
