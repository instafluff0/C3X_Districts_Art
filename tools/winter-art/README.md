# Winter cities and districts

Snow-covered versions of C3X's Winter day/night art for the city sheets and the district
sheets. Every hour is included, and every file is a strict Civ3 PCX.

| Path (from the repo root) | What | Files |
|---|---|---|
| `Art-dev/VanillaTerrain/Winter/` | The 10 city sheets (`rAMER rASIAN rEURO rMIDEAST rROMAN`, `AMERWALL … ROMANWALL`): `1200`, the other 23 hours, `Annotations`. Its `1200` also holds the Winter terrain. | 250 |
| `Art-dev/Districts/Winter/` | 49 district sheets: `1200`, the other 23 hours, and 48 `Annotations` | 1224 |
| `tools/winter-art/` | This folder: the generator, validators and installer | |
| `tools/daynight/` | The day/night scripts the pipeline runs (shared with the other seasons) | |

- **`NaturalWonders.pcx`.** The copy in `Art-dev/Districts/Winter/1200/` is separate, earlier
  work. It isn't part of this set, and the tools leave it alone.
- **Instafluff_Scenario.** The scenario repo carries its own installed copies, committed there
  as `d9d1f37`. They are the same files plus 4 scenario-only districts: `SolarFarm`,
  `TechnologyPark`, `WondersCustom` and `WondersCustomTall`. The scenario keeps its city
  annotations as `Winter/1200/<name>_lights.PCX` rather than in `Annotations/`.
- **Base game install.** Installed into `C3X_R28` and the scenario on 2026-12-02.

Previews (stock on top, winter below, on real Winter terrain):

| | |
|---|---|
| [Cities at noon](previews/cities_noon.png) | [Walled cities at noon](previews/walled_cities_noon.png) |
| [Cities, 03:00 to 23:00](previews/cities_day_cycle.png) | [Districts, across the day](previews/districts_day_cycle.png) |

## After a C3X upgrade

A new C3X release unpacks into a new folder such as `Conquests/C3X_R29` with stock art, so
the winter art has to go in again. `install.py` needs only Python 3, nothing else:

```bash
cd tools/winter-art
python3 install.py path/to/Conquests/C3X_R29            # check: says what it would do
python3 install.py path/to/Conquests/C3X_R29 install
```

[`stock_r28.md5`](stock_r28.md5) lists all 1474 files with the md5 of their stock C3X R28
versions. For each game file of the same name (any letter case; the game's spelling is kept),
the installer does one of four things:

- **replace:** the file is still the stock R28 version, so the winter one goes in.
- **current:** the file already matches `Art-dev`.
- **changed:** C3X (or someone) changed the file, so the winter version may be out of date. It
  is left alone and listed. Look at it, then use `--force` to replace it anyway, or regenerate
  that sheet from the new stock art.
- **missing:** the release doesn't have the file. It is listed.

Replaced files are backed up first, in `work/backup/<C3X folder name>/`; an existing backup is
never overwritten. `install.py <folder> restore` puts them back.

## Regenerating

Use this to change the snow, or to rebuild from a C3X release whose stock art changed.

**Setup**

```bash
cd tools/winter-art
python3 -m venv work/venv && work/venv/bin/pip install -r requirements.txt
export PY=$PWD/work/venv/bin/python
export C3X_STOCK_ART=/path/to/unzipped/C3X_R28/Art     # untouched stock art from the release zip
```

- **Stock art.** `python3 install.py /path/to/unzipped/C3X_R28` should report `replace 1474`,
  which means every file is stock.
- **Scenario-only sheets.** These also need the scenario's art from before the winter commit:
  ```bash
  mkdir -p work/scen_stock
  git -C path/to/Instafluff_Scenario archive 7646fd4 Art/Districts/Winter | tar -x -C work/scen_stock
  export SCENARIO_STOCK_ART=$PWD/work/scen_stock/Art
  ```
- **Where output goes.** Everything is written under `work/`, which git ignores; set
  `WINTER_WORK` to use another folder. The tools refuse to write into a game `Art` folder or
  the stock art.

**Cities**

```bash
$PY build.py work/cities/1200                          # + work/cities/1200/_preview/*.png
$PY annot.py work/cities/1200 work/cities/Annotations
S=work/stage/cities/Winter; mkdir -p $S/1200 $S/Annotations
cp work/cities/1200/*.PCX $S/1200/; cp work/cities/Annotations/*.PCX $S/Annotations/
./stage_run.sh $S && $PY normalize_hours.py $S
$PY strict_validate.py $S/1200 rAMER rASIAN rEURO rMIDEAST rROMAN AMERWALL ASIANWALL EUROWALL MIDEASTWALL ROMANWALL
```

**Districts**

```bash
$PY districts.py work/districts/1200                   # all sheets, or name a few
$PY dannot.py work/districts/1200 work/districts/Annotations
S=work/stage/districts/Winter; mkdir -p $S/1200 $S/Annotations
cp work/districts/1200/* $S/1200/; cp work/districts/Annotations/* $S/Annotations/
./stage_run.sh $S && $PY dnormalize.py $S && $PY dvalidate.py $S
```

**Publishing the result**

- **Base set.** Copy the staged files in `1200`, the hour folders and `Annotations` over the
  ones in `Art-dev/VanillaTerrain/Winter` (cities) or `Art-dev/Districts/Winter`. Copy files,
  not whole folders: `VanillaTerrain/Winter/1200` also holds the terrain. The scenario-only
  sheets belong in the scenario repo, not here.
- **Check before committing.** Run `$PY dvalidate.py ../../Art-dev/Districts/Winter`, and
  `strict_validate.py ../../Art-dev/VanillaTerrain/Winter/1200` with the 10 city names.
- **Stock files changed.** If the stock files changed, update `stock_r28.md5` too.

**Verified 2026-12-02.** Run from this folder against the stock R28 art, every step above
reproduced the committed files byte for byte: all 1474 base files and the 4 scenario-only
sheets.

**Rechecked 2026-12-12**, after the day/night scripts moved to `tools/daynight` and the cities
to `Art-dev/VanillaTerrain/Winter`. From the committed `1200` and `Annotations`, `stage_run.sh`
and the normalizers rebuilt all 230 city and 1127 district hour files byte for byte, and so did
`tools/daynight/generate.sh` plus the normalizers for 0300.

**Previews.** Each script's usage is at its top.

| Script | Arguments | Shows |
|---|---|---|
| `sheets.py` | `<new_dir> <dest_dir> [hour]` | Stock vs new, cities, at game scale |
| `cycle_sheet.py` | `<stage> <stock season> <stock 1200> <png>` | Cities across the day |
| `zoom.py` | `<new_dir> <name> <x0,y0,x1,y1> <scale> <tag>` | An enlarged crop of one city sheet |
| `dpreview.py` | `<new_dir> <dest_dir> [hour] [names]` | One PNG per district sheet |
| `dmosaic.py` | `<new_dir> <png> [hour] names…` | One PNG for many district cells |
| `dcycle.py` | `<stage> <png> name[:row:col]…` | Districts across the day |

## Civ3 PCX rules (checked by `strict_validate.py` and `dvalidate.py`)

Both validators decode the RLE themselves rather than trusting Pillow.

- **Format.** 8 bpp, 1 plane, RLE v5.
  - The 128-byte header is copied from the stock file of the same name. Pillow writes dpi
    100, so `civ3pcx.save_pcx` writes the file itself.
  - Scanlines are padded like the originals.
  - RLE runs never cross scanlines.
- **Reserved indices.** Index 254 = `#00FF00` and 255 = `#FF00FF`, both reserved. Opaque
  pixels use only indices 0–253.
- **Forbidden palette entries.** No entry in 0–253 equals magenta, green, or a day/night
  light-key colour. `civ3_city_lights.py` matches keys by exact RGB, so a stray match would
  light up a pixel.
- **Cities.** Transparency is on 255 and matches the stock mask exactly.
  - The Firaxis originals put a few opaque pixels on 254 (rAMER 30, rEURO 87). That content
    now uses 0–253.
  - One ASIANWALL background speck painted magenta on index 0 is now transparent.
- **Districts at 1200.** These use 254 outside the tile diamond and 255 inside it, and both
  masks are kept exactly.
- **District hours.** All transparency is on 255 and no pixel uses 254, like the stock hour
  files.
- **Annotations.** Annotations keep their own stock header: five have a different dpi from
  their sheet.
- **Protected pixels.** EntertainmentComplex pixels in `PROTECTED_RANGES_ENT_COMPLEX` keep
  their colours, because `civ3_day_night.py` freezes them at night.

## How the snow is applied

### Cities (`winterize.py`)

Every pixel gets a snow coverage value from 0 to 1. Its brightness comes from the original
shading, mapped through a ramp sampled from the Winter terrain tiles. The result matches the
surrounding snow: lit areas are about `#E8F0FB` and shade is bluish.

- **Ground.** Grass and dirt between buildings are found with a smoothed green/yellow-green
  score. Dark olive counts as ground only next to lit grass, because Firaxis' ambient light
  makes shaded walls the same olive.
- **Roofs.** Saturated thatch, terracotta and shingle get snow on lit slopes. Darker grooves
  keep the material showing.
- **Edge caps.** Pixels brighter than what lies just above them get snow: ridges, wall tops
  and sills. This is what finds slate, Asian tile and modern ledges.
- **Smooth surfaces.** Smooth bright surfaces (flat roofs, plazas) get more snow than busy
  ones such as window-gridded walls.
- **Rim.** The yellow fringe under each sprite becomes snow.
- **Everything else** gets a slight cool, desaturated grade.
- **Tuning.**
  - Per era: the industrial and modern rows protect brick.
  - Per civ: Asian paths count as ground. Roman and Mideast sandstone is snowed lightly.

### Districts (`districts.py`, with extra knobs in `winterize.py`)

- **Sand lots.** These count as ground (`yellow_ground` with a texture gate). `yel_relief`
  keeps mounds and steps readable.
- **Walls.** Sandstone walls are snowed less in early eras. Neighborhoods use the city
  profile.
- **Trees and hedges.** `tree_mode` keeps them green, with a light dusting.
- **Thin structures.** `thin_guard` keeps pylons, scaffolds and cables from turning into white
  blobs. EnergyGrid also uses `pylon_zone`.
- **Painted reds.** Torii, lighthouses and signs keep most of their colour (`keep_red`).
- **Water.** Canal, Park, HolySite, WaterPark and Wonders_3 water is recoloured to Winter
  water with an affine map fitted on the Summer→Winter water tiles.
- **One-off fixes.**
  - The WonderDistrict crane is excluded (`nosnow_boxes`).
  - The Wonders sheets don't treat sand as ground, so the pyramids and Colosseum keep their
    stone.
- **Left alone.** `NaturalWonders` (it has its own winter art), `WindFarm` (an empty sheet) and
  the template files.

## How the hours are made

`stage_run.sh <season dir>` repeats [`tools/daynight/generate.sh`](../daynight/README.md) →
`process_art_set` for one season folder, and reads every setting from it.

1. It copies `Annotations/*_lights.pcx` into `1200/`.
2. `civ3_day_night.py` copies each sheet into every hour folder and re-tints only the palette.
   Indices are kept, and magenta and the light keys are left untinted.
3. `civ3_city_lights.py` handles the night hours (18–6). It builds glows from the exact
   key-colour pixels of `<name>_lights.pcx`, composites them, and re-quantises.
4. `civ3_postprocess_pixels.py --remove-all-green` runs, then the `_lights` copies are deleted.

After that, `normalize_hours.py` (cities) or `dnormalize.py` (districts) puts 254 = `#00FF00`
back. `civ3_day_night.py` blackens it, though no pixel uses it. The normalizers also restore
the stock header. They check that indices and RGB are unchanged.

**The quantiser fix.** `tools/daynight/` holds C3X's DayNight scripts with one change.
`civ3_city_lights.py`'s `save_with_palette_and_magic` quantises only opaque pixels, into
0–253. Upstream quantises to 256 colours and only pins magenta, so about 20 opaque pixels per
file land on 254. That bug is still in C3X's own copy, and today's stock Summer, Fall and Spring
night files show it.

**Pipeline check.** `dryrun.sh` runs one hour the same way. Fed the stock art and
annotations, the pipeline reproduces the shipped Winter day hours index for index. Night hours
differ only by quantiser noise and that bug.

**Notes**

- **Use `stage_run.sh`, not `generate.sh`, for this.** `generate.sh` processes every season in
  its build folders, and it doesn't run the normalizers.
- **Older copies of `civ3_day_night.py`.** Some older copies glob `*.pcx` case-sensitively and
  silently skip the uppercase `.PCX` city files. Use the copy in `tools/daynight/` (the
  default), or another through `DNS=… ./stage_run.sh`.
- **Not included.** `DESTROY.PCX` (ruins) isn't in this set; it could go through the same
  generator.

## Files

| File | What |
|---|---|
| `paths.py` | Every location the tools use: `C3X_STOCK_ART`, `SCENARIO_STOCK_ART`, `WINTER_WORK`, and which `Art-dev` folder holds each game file |
| `winterize.py`, `wlib.py` | The snow model and shared helpers |
| `civ3pcx.py` | Palette building, quantisation, the PCX writer and basic checks |
| `build.py`, `annot.py`, `strict_validate.py`, `normalize_hours.py` | Cities |
| `districts.py`, `dannot.py`, `dvalidate.py`, `dnormalize.py` | Districts (per-sheet settings live in `districts.CONF`) |
| `stage_run.sh`, `dryrun.sh` | Run the day/night scripts in `../daynight/` on one season |
| `install.py`, `stock_r28.md5` | Installing into a C3X folder |
| `preview.py`, `sheets.py`, `cycle_sheet.py`, `zoom.py`, `dpreview.py`, `dmosaic.py`, `dcycle.py` | Previews |
