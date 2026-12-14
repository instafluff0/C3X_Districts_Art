#!/usr/bin/env bash
# make.sh: the whole gif. Takes whatever frames are missing (all 96 the first time, about 16
# minutes), checks them, and assembles $GIF_OUT with $GIF_CROP. With the frames already taken it
# takes a few seconds, so changing the crop, quality or frame rate is cheap.
set -euo pipefail
source "$(dirname "$0")/env.sh"
"$HERE/frames.sh"
"$PY" "$HERE/check_frames.py" $GIF_CROP
"$PY" "$HERE/assemble.py" $GIF_CROP "$GIF_OUT" "$GIF_QUALITY" "$GIF_FPS"
size=$(stat -f %z "$GIF_OUT")
if [ "$size" -gt 10000000 ]; then
  echo "Note: over 10 MB, more than CivFanatics takes. Try GIF_QUALITY=90." >&2
fi
