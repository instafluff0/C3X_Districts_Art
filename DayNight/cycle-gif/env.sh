# Settings for shot.sh and frames.sh. Set any of them in the environment to override.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

: "${CIV3_RECOMP:?set CIV3_RECOMP to the folder holding the headless runner build-macos/civ3 and its work/}"
: "${CIV3_GAME:=$CIV3_RECOMP/game}"               # the game folder; only read, never written
: "${GIF_SAVE:=for_gif2.SAV}"                      # in $CIV3_GAME/Conquests/Saves
: "${GIF_WORK:=$(dirname "$HERE")/build/cycle_gif}"  # clones, frames, logs and gifs (git ignores build/)
: "${PY:=$HERE/../.venv/bin/python}"
# What to press once the save has loaded: Enter, then a click on the minimap that centres the
# view on Kyoto. Both depend on the save.
: "${GIF_KEYS:=--key 0x0D@18 --click 220,712@22}"
: "${GIF_PLAY:=32}"                                # seconds from launch to the shot
: "${GIF_WORKERS:=6}"                              # games running at once in frames.sh
# The gif: crop as "x y width height" on the 1024x768 screen, gifski quality and frame rate.
# This crop takes in Kyoto, its neighbourhoods, the colosseum and the volcano's glow.
: "${GIF_CROP:=290 144 480 384}"
: "${GIF_QUALITY:=95}"
: "${GIF_FPS:=3}"                                 # about 330 ms an hour: a 32 s loop
: "${GIF_OUT:=$GIF_WORK/cycle.gif}"
export CIV3_RECOMP CIV3_GAME GIF_SAVE GIF_WORK PY GIF_KEYS GIF_PLAY GIF_WORKERS GIF_CROP GIF_QUALITY GIF_FPS GIF_OUT
