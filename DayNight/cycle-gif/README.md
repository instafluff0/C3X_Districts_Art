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

**3. Make the gif:**

```bash
./make.sh
```

It takes the 96 frames into `../build/cycle_gif/frames`, about 16 minutes with 6 games at once,
checks them, and writes `../build/cycle_gif/cycle.gif`. The crop, quality and frame rate are
`GIF_CROP`, `GIF_QUALITY` and `GIF_FPS`. Frames already taken are kept, so trying another crop
takes seconds:

```bash
GIF_CROP="290 144 480 360" GIF_OUT=../build/cycle_gif/test.gif ./make.sh
```

- **New save.** Delete `../build/cycle_gif/frames` first. `frames.sh` records the save and keys
  the frames came from, and refuses to mix in frames from another.
- **Art or config changed.** Delete `../build/cycle_gif/clones` too.

`check_frames.py` fails if a frame is missing, if a turn ended, or if anything inside the crop
moved. CivFanatics takes gifs up to about 10 MB. At quality 95, 96 frames of 480×384 come to
9.5 MB. Quality 90 saves about another tenth.

## How a frame is taken

Each frame is its own run of the game. A day/night or season change would otherwise need
the turn to end, and that changes the map. `shot.sh` gets a copy of the game ready, then runs
the game headless: no window and no sound. The steps:

1. Write the copy's C3X config to pin the hour and season, with C3X's tile animations off.
2. Write the hour and season into the copy's save too, since the save's own values win on load.
3. Make that save the one the game loads as the latest.
4. Start the game. From the main menu, choose Load Game and confirm the latest save.
5. Once the turn begins, press Enter, then click the minimap to move the view.
6. At 32 seconds, save the 1024×768 screen and stop.

That's 96 runs of about 33 seconds each. `frames.sh` runs 6 at once, each in its own copy of
the game, so all 96 take about 16 minutes.

## The first gif, 2026-12-13

- **Save:** `for_gif2.SAV`, a scenario save at 555 AD with the view moved to Kyoto
  (`GIF_KEYS` as in `env.sh`).
- **Crop:** 290,144 at 480×384, taking in Kyoto, its neighbourhoods and the colosseum.
  - At 360 tall the bottom edge cut off the volcano's glow, except in Winter, where snow fills
    the crater higher up.
- **Gif:** quality 95 at 5 fps, so each hour shows for 200 ms and the loop takes 19 s. 9.5 MB.
  - At 8 fps the hours went by too fast. The frame rate doesn't change the file size.

Remade on 2026-12-15 with that day's Winter art, at 2 fps: each hour shows for 500 ms and the
loop takes 48 s. 5 fps and then 3 fps still went by too fast. Only the 24 Winter frames were
retaken. Summer noon and Fall 22:00, retaken in the new clones, matched the old frames pixel for
pixel, so the other seasons' frames were kept.

Winter's 24 frames were retaken on 2026-12-17 with its softer evening (`WINTER_EVENING`, see
[`..`](../README.md#changes-from-c3xs-copy)), in fresh clones. 0000–0200 and 0700–1200 came out
pixel for pixel as before; 0300–0600 and 1300–2300 changed. Since then `check_frames.py`
doesn't expect Winter's 2100–2300 to match its 0100–0300. The gif is 9.6 MB.

What was learned making it:

- **Nothing in the crop moves.** The earlier save had a galley in the lake west of Kyoto, and
  its sail and oars wouldn't hold still. `check_frames.py`'s same-art test confirms the crop.
- **C3X's tile animations are off in the clones** (`enable_custom_animations = false`), so
  falling snow and animals don't move either.
- **Some night hours match.** 0300 and 2100, 0200 and 2200, and 0100 and 2300 share the same
  art, so those frames look identical.
- **Snow-capped volcanoes stay dark at night.** They use `Volcanos-snow.pcx`, which has no
  lights annotation. Only the plain, forest and jungle volcanoes glow. None are snow-capped in
  this view.

## Files

| File | What |
|---|---|
| `env.sh` | The settings |
| `savecycle.py` | Reads or sets the hour and season stored in a save |
| `shot.sh` | One screenshot at an hour and season, in a game clone |
| `make.sh` | The whole gif: frames, check, assemble |
| `frames.sh` | All 96 frames, several games at once |
| `animated.py` | Finds what moves between shots |
| `check_frames.py` | Checks the frames before assembling |
| `assemble.py` | Crops, labels and makes the gif |
