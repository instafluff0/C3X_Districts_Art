# Day/night generator

These scripts make the 24 hourly versions of the day/night art, for every season, from each
season's `1200` sheets and light annotations. They handle both the terrain and city sheets
(`Art/DayNight`) and the district sheets (`Art/Districts`).

They were copied from C3X's `DayNight/` folder at C3X commit `52aaac6`. This copy is the one to
use and change. C3X still has its own copy, without the changes below.

## Changes from C3X's copy

- **Quantiser fix in `civ3_city_lights.py`.** Night hours quantise only opaque pixels, into
  indices 0–253, so no opaque pixel lands on the reserved index 254. C3X's copy puts about 20
  per file there, and today's stock Summer, Fall and Spring night files show it. More in
  [the winter-art notes](../winter-art/README.md#how-the-hours-are-made). The fix needs numpy,
  so `requirements.txt` now lists it.
- **`generate.sh` takes its folders as settings** (`DAYNIGHT_DATA_DIR`, `DISTRICT_DATA_DIR`)
  instead of C3X's `../Art/...`. It runs from any folder, uses `$PY` (default `python3`), takes
  `ONLY_HOUR` from the environment, and refuses to write into `Art-dev`.
- **macOS.** `generate.sh` runs on macOS's bash 3.2. C3X's copy uses `${var,,}`, which needs
  bash 4.

## Building the hours

`generate.sh` writes the hour folders next to each season's `1200` and `Annotations`, in place,
so it works on copies in `build/` (git-ignored). `build/DayNight` and `build/Districts` are laid
out like the game's `Art/DayNight` and `Art/Districts`: one folder per season.

| Game folder | Source |
|---|---|
| `Art/DayNight/<Season>/1200`, `Annotations` | `Art-dev/VanillaTerrain/<Season>/1200`, `Annotations` |
| `Art/Districts/Summer/1200` | C3X's `Art/Districts/Summer/1200`: these ship with C3X |
| `Art/Districts/Summer/Annotations` | `Art-dev/Districts/Summer/Annotations` |
| `Art/Districts/Winter/1200`, `Annotations` | `Art-dev/Districts/Winter/1200`, `Annotations` |

A season folder that lacks a `1200` sheet or an annotation gets Summer's copy (`BASE_SEASON`)
when it's built. That's how the Fall and Spring districts are made, from empty season folders.

```bash
cd tools/daynight
python3 -m venv build/venv && build/venv/bin/pip install -r requirements.txt
export PY=$PWD/build/venv/bin/python
A=../../Art-dev
C3X=path/to/C3X                      # a C3X checkout, for the Summer district sheets

for s in Summer Fall Spring Winter; do
  mkdir -p build/DayNight/$s
  cp -R $A/VanillaTerrain/$s/1200 $A/VanillaTerrain/$s/Annotations build/DayNight/$s/
done
mkdir -p build/Districts/{Summer,Fall,Spring,Winter}
cp -R "$C3X/Art/Districts/Summer/1200" $A/Districts/Summer/Annotations build/Districts/Summer/
cp -R $A/Districts/Winter/1200 $A/Districts/Winter/Annotations build/Districts/Winter/

bash generate.sh                     # ONLY_HOUR=0300 bash generate.sh for a quick look
```

**Then put the finished Winter cities and districts on top.** Their committed hours also went
through the winter-art normalizers, which `generate.sh` doesn't run (see
[`../winter-art`](../winter-art/README.md)). `generate.sh` leaves `1200` as it is, so only the
other hours need copying:

```bash
for h in $(seq -f %02g00 1 24); do
  [ $h = 1200 ] && continue
  cp $A/VanillaTerrain/Winter/$h/* build/DayNight/Winter/$h/
  cp $A/Districts/Winter/$h/* build/Districts/Winter/$h/
done
```

`build/DayNight` and `build/Districts` can then go into a game's `Art/` folder or a release zip.
Delete the `Annotations` folders and the `.gitignore` files first; the game doesn't use them.

## Files

| File | What |
|---|---|
| `generate.sh` | Builds every hour of every season in the two data folders; all the look settings live here |
| `civ3_day_night.py` | Re-tints each sheet's palette for every hour |
| `civ3_city_lights.py` | Adds the night glows, from the key colours in `*_lights.pcx` |
| `civ3_postprocess_pixels.py` | Removes `#00FF00` pixels from the output |
| `protected_pixels.py` | EntertainmentComplex pixels that keep their colours at night |
| `civ3_day_night_orig.py` | An older version (v4.3) of `civ3_day_night.py` |
| `flc_night_darkener.py`, `flc_zoom_out.py` | Darken an FLC animation like `civ3_day_night.py` does; shrink an FLC inside its canvas |
| `pcx_sheet_to_civ3_flc_flicker.py`, `test_light_flc.sh` | Make flickering FLC light overlays from a `*_lights.pcx` sheet |
| `mp4_to_civ3_pcx.py` | Build a Civ3-style sheet from an MP4 |
| `copy_rotate_civ3_pcx_rows.py` | Copy a sheet's first animation row into the other 3 directions |
| `rgb_to_civ3_indexed_pcx.py`, `swap_green_magenta_indices.py` | Convert an RGB PCX to Civ3's indexed format; move green and magenta to 254 and 255 |
| `find_least_used_colors.py`, `find_unused_palette_indexes.py` | Find palette slots to reuse |
