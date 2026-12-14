# The day/night and seasons gif

These scripts make a gif of one spot on the map through every hour of every season: 96 frames,
starting at Summer noon, with the season changing at midnight. Each frame is a real screenshot
of the game with C3X, taken headless at a pinned hour and season. The art comes from whatever
the game folder has installed, here the Instafluff scenario's.

## What it needs

- **macOS.** The game copies are APFS clones (`cp -c`), which take seconds and no disk space.
- **A headless game runner.** `CIV3_RECOMP` is the folder holding `build-macos/civ3` and its
  `work/`. The game folder defaults to `$CIV3_RECOMP/game`; set `CIV3_GAME` to use another. The
  game folder is only read: every shot runs in a clone, under `../build/cycle_gif/clones`.
- **gifski** (`brew install gifski`), and `../.venv` with `numpy`, `scipy` and `Pillow`.

All the settings are in [`env.sh`](env.sh). The ones a new save is likely to need:
`GIF_SAVE` (the save's file name in `Conquests/Saves`) and `GIF_KEYS` (what to press after
loading).

## Making it

```bash
export CIV3_RECOMP=path/to/the/runner
cd DayNight/cycle-gif
```

**1. Make a save.** Pick a spot with no units that move: every unit plays an idle animation on
the game's real clock, so each frame would catch it at a different moment.

- Fortified units stand still, but the selected unit blinks.
- If no unit needs orders, the turn ends on its own. If that happens during a shot, the hour
  moves. So it's fine for the game to select a unit away from the spot, then move the view
  with a click on the minimap.
- The save keeps its own hour and season, which win over the config, so `shot.sh` sets both
  in a copy of the save ([`savecycle.py`](savecycle.py)).

**2. Find a still crop.** Take three shots of one hour at different moments, then see what moved:

```bash
mkdir -p ../build/cycle_gif/clones ../build/cycle_gif/test
for t in 32 33 35; do
  c=../build/cycle_gif/clones/t$t
  [ -e $c ] || /bin/cp -cR "${CIV3_GAME:-$CIV3_RECOMP/game}" $c
  ./shot.sh $c 12 summer ../build/cycle_gif/test/s12_$t.ppm $t &
done; wait
../.venv/bin/python animated.py ../build/cycle_gif/test/s12_*.ppm
```

`animated.py` lists a box around everything that moved and marks it in magenta. Choose a crop
that misses all of it, plus the map panels and the black of unexplored land.

**3. Take the 96 frames:** about 16 minutes with 6 games at once.

```bash
./frames.sh
```

A rerun only takes the frames that are missing. Delete `../build/cycle_gif/frames` to start
over, for example after a new save, and `../build/cycle_gif/clones` after the game's art or
config changes.

**4. Check and assemble:**

```bash
../.venv/bin/python check_frames.py 290 144 480 360
../.venv/bin/python assemble.py 290 144 480 360 ../build/cycle_gif/cycle.gif 95 8
```

`check_frames.py` fails if a frame is missing, if a turn ended, or if anything inside the crop
moved. CivFanatics takes gifs up to about 10 MB. At quality 95, a 480×360 gif of 96 frames is
about 9 MB. Quality 90 saves about another tenth.

## The first gif, 2026-12-13

- **Save:** `for_gif2.SAV`, a scenario save at 555 AD with the view moved to Kyoto
  (`GIF_KEYS` as in `env.sh`).
- **Crop:** 290,144 at 480×360, taking in Kyoto, its neighbourhoods and the colosseum.
- **Gif:** quality 95 at 8 fps, 8.8 MB.

What was learned making it:

- **Nothing in the crop moves.** The earlier save had a galley in the lake west of Kyoto, and
  its sail and oars wouldn't hold still. `check_frames.py`'s same-art test confirms the crop.
- **C3X's tile animations are off in the clones** (`enable_custom_animations = false`), so
  falling snow and animals don't move either.
- **Some night hours match.** 0300 and 2100, 0200 and 2200, and 0100 and 2300 share the same
  art, so those frames look identical.

## Files

| File | What |
|---|---|
| `env.sh` | The settings |
| `savecycle.py` | Reads or sets the hour and season stored in a save |
| `shot.sh` | One screenshot at an hour and season, in a game clone |
| `frames.sh` | All 96 frames, several games at once |
| `animated.py` | Finds what moves between shots |
| `check_frames.py` | Checks the frames before assembling |
| `assemble.py` | Crops, labels and makes the gif |
