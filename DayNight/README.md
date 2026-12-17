# Day/night and seasonal art: scripts

`generate.sh` builds what players install: all 24 hours of Summer, Fall, Winter and Spring, for
the terrain and city sheets and for the districts. It reads the noon art in [`../Art`](../Art)
and writes everything to `../dist`, which git ignores. `../Art` is never written to.

## Setup (once)

```bash
cd DayNight
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

`generate.sh` uses `.venv` when it exists. The versions in `requirements.txt` are pinned so a
release can be rebuilt byte for byte; the art was made with Python 3.9.6.

## Making a release

```bash
cd DayNight
bash generate.sh
git tag release-2026-12-12          # the commit this release was built from
```

A full build takes several minutes. It:

1. Builds each season of `DayNight` and `Districts` in `dist/<kind>/<Season>/`:
   - `1200` gets Summer's sheets, then the season's own sheets on top. A season only needs the
     sheets it changes; the Fall and Spring districts are all Summer's.
   - The light annotations come together the same way, outside `dist`.
   - Then the other 23 hours are made from `1200`.
   - Files directly in `Art/Districts` (the district buttons and income icons) are copied as
     they are. The artists' templates (`_template.PCX`, `HolySite_template.PCX`,
     `_template_natural_wonders.pcx`) are left out, since the game doesn't load them.
2. Normalizes the hours of the snowy Winter cities and districts, as [`winter-art`](winter-art/README.md)
   always has.
3. Runs `check_release.py`. C3X falls back to the base game art if any file for the current
   season and hour fails to load, so the check makes sure every hour has every file C3X's loader
   reads, plus every district sheet.
4. Writes `dist/C3X-DayNight-Seasons-<version>.zip`. It holds `DayNight/`, `Districts/` and a
   `README.txt` for players ([`release_readme.txt`](release_readme.txt)). Players copy the two
   folders into their C3X folder's `Art/`.

`<version>` is the latest `release-*` tag (or the commit), plus `-dirty` if there were
uncommitted changes. Since `dist` isn't in git, any tagged release can be rebuilt by checking out
its tag and running `generate.sh` again.

## While tuning

```bash
SEASONS=Winter ONLY_HOUR=0300 bash generate.sh      # one season, one hour: about 15 seconds
SEASONS="Fall Spring" bash generate.sh               # some seasons, every hour
```

Partial builds update just those folders in `dist` and aren't checked or zipped. All the look
settings (warmth, darkness, light styles and so on) are at the top of `generate.sh`.

Other settings: `NOON_ANCHOR=no`, `DAWN_GOLD=0`, `SUNSET_GLOW=0`, `WINTER_EVENING=1`,
`WINTER_SNOW_SHADING=0` (see below), `ZIP=no`, `PY`, `SOURCE_DIR`, `OUT_DIR`.

## Changes from C3X's copy

These scripts were copied from C3X's `DayNight/` folder at C3X commit `52aaac6`. C3X still has
its own copy, without these changes.

- **Builds into `dist`, not in place.** C3X's `generate.sh` writes the hours next to the sources
  in `../Art`. This one copies the sources into `dist` first, fills each season from Summer
  there, leaves the annotations out, and then checks and zips the result.
- **Quantiser fix in `civ3_city_lights.py`.** Night hours quantise only opaque pixels, into
  indices 0–253, so no opaque pixel lands on the reserved index 254. C3X's copy puts about 20
  per file there, and today's stock Summer, Fall and Spring night files show it. More in
  [the winter-art notes](winter-art/README.md#how-the-hours-are-made). The fix needs numpy.
- **Noon is the brightest hour** (`NOON_ANCHOR="yes"`, `civ3_day_night.py --noon-anchor`). The
  tint model's own noon is about 11% brighter and a little warmer than the untouched `1200`
  sheets, so C3X's 1000, 1100, 1300 and 1400 come out brighter than 1200 (1100 by about 4%).
  The anchor divides each hour's brightness and colour multipliers by their noon values. It
  works fully at noon and fades out with daylight², so 1100 and 1300 now sit just under 1200
  (about 99.5%), 0800–0900 and 1500–1600 are 3–6% darker than before, and the night hours
  (1800–0600) don't change. On top of that, no palette colour may be brighter than the same
  colour at 1200: contrast and saturation alone would lift snow and white walls about 1% over
  noon at 1000–1400. So for every sheet, every pixel at every hour is at most as bright as at
  1200. `1200` is never touched. `NOON_ANCHOR=no bash generate.sh` gives C3X's look.
- **Golden dawn, rose sunset** (`DAWN_GOLD=1.0`, `SUNSET_GLOW=1.0`; `civ3_day_night.py
  --dawn-gold 1 --sunset-glow 1`). C3X's model is symmetric around noon, so 0700 is the same
  file as 1700 and dawn simply looks like dusk. Two bumps now give the ends of the day their own
  light. The golden dawn peaks an hour after sunrise (0700): strong at 0700–0800, a hint at
  0600, gone by 1000. The rose sunset peaks an hour before sunset (1700): it builds from 1500,
  and has faded by 1900, so the purple twilight is kept. Each lifts brightness a little, takes
  back some of the grey and night blue, and blends colours part-way toward a gold or rose copy
  of their own brightness, like a warming photo filter. Blue-leaning colours (water, the blue
  shade on snow) mostly keep the plain tint, so water doesn't turn green and shadows stay cool.
  The settings are `GOLDEN_DAWN`, `SUNSET_GLOW` and `GLOW_COOL_PROTECT` in
  `civ3_day_night.py`. Night hours (2000–0400) and `1200` don't change, and the noon cap still
  holds. `DAWN_GOLD=0 SUNSET_GLOW=0` turns both off.
- **A softer Winter evening** (`WINTER_EVENING=0.6`, `WINTER_SNOW_SHADING=1`). Snow shows the
  light's colour at full strength, so the rose sunset that reads well on grass turned Winter's
  snowfields pink. From 1800 the evening greying also flattened the snow into blotchy patches
  of one colour. Two changes, for Winter only; the other seasons build byte for byte as before.
  - `WINTER_EVENING` scales Winter's rose glow and the evening half of its warmth
    (`civ3_day_night.py --sunset-glow 0.6 --sunset-warmth 0.6`). 1700 turns lavender-pink and
    1800 a soft violet. The warmth curve is wide, so every hour from 1300 to 2300 is a little
    cooler: 1500 goes from pinkish to lavender, and the night eases into 2400 with less red.
    Mornings, `1200` and 2400 don't change.
  - `WINTER_SNOW_SHADING` gives snow back the shading the twilight tint takes away
    (`snow_shading.py`, `--snow-shading 1`). Snow's depth is in small differences: drifts a
    little bluer and darker than the lit snow. The evening greying shrinks them: Winter's
    desert kept about 60% of its noon colour variation at 1800 and 40% at 1900.
    For the snow-like colours (light and nearly grey at noon), it moves each colour's offset from
    the average snow back toward its noon offset, by the share the hour lost, and keeps the
    hour's average colour. It is full at 0600 and 1800 and fades out over about 3½ hours either
    side; hours that lost no shading (1200, the golden 0700–0900) are left alone. It measures
    the snow on Winter's terrain noon sheets (`--snow-reference`: Summer's `1200` with Winter's
    own on top) for every set, so a colour changes the same way on the terrain and the
    districts. No colour gets brighter than at noon.
  - Together they change Winter's 0300–0600 and 1300–2300. `WINTER_EVENING=1
    WINTER_SNOW_SHADING=0` builds the earlier Winter.
- **macOS.** `generate.sh` runs on macOS's bash 3.2. C3X's copy uses `${var,,}`, which needs
  bash 4.

## Files

| File | What |
|---|---|
| `generate.sh` | Builds, checks and zips the release; all the look settings live here |
| `check_release.py` | The completeness check (standard library only) |
| `release_readme.txt` | The install note that goes in the zip |
| `civ3_day_night.py` | Re-tints each sheet's palette for every hour |
| `snow_shading.py` | Winter's twilight snow shading (`civ3_day_night.py --snow-shading`) |
| `civ3_city_lights.py` | Adds the night glows, from the key colours in `*_lights.pcx` |
| `civ3_postprocess_pixels.py` | Removes `#00FF00` pixels from the output |
| `protected_pixels.py` | EntertainmentComplex pixels that keep their colours at night |
| `winter-art/` | Makes the snowy Winter cities and districts ([README](winter-art/README.md)) |
| `cycle-gif/` | Makes a gif of one spot through every hour and season, from game screenshots ([README](cycle-gif/README.md)) |
| `civ3_day_night_orig.py` | An older version (v4.3) of `civ3_day_night.py` |
| `flc_night_darkener.py`, `flc_zoom_out.py` | Darken an FLC animation like `civ3_day_night.py` does; shrink an FLC inside its canvas |
| `pcx_sheet_to_civ3_flc_flicker.py`, `test_light_flc.sh` | Make flickering FLC light overlays from a `*_lights.pcx` sheet |
| `mp4_to_civ3_pcx.py` | Build a Civ3-style sheet from an MP4 |
| `copy_rotate_civ3_pcx_rows.py` | Copy a sheet's first animation row into the other 3 directions |
| `rgb_to_civ3_indexed_pcx.py`, `swap_green_magenta_indices.py` | Convert an RGB PCX to Civ3's indexed format; move green and magenta to 254 and 255 |
| `find_least_used_colors.py`, `find_unused_palette_indexes.py` | Find palette slots to reuse |
