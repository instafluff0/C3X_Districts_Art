# Winter cities and districts

Snow-covered versions of C3X's Winter day/night art for the city sheets, the district sheets
and the terrain buildings (forts, camps, the mine, barricades). Every file is a strict Civ3 PCX.

| Path (from the repo root) | What | Files |
|---|---|---|
| `Art/DayNight/Winter/` | The 10 city sheets (`rAMER rASIAN rEURO rMIDEAST rROMAN`, `AMERWALL … ROMANWALL`) and `TerrainBuildings.PCX` in `1200`, and the cities' 10 `Annotations`. `1200` also holds the Winter terrain. | 21 |
| `Art/Districts/Winter/` | 49 district sheets in `1200`, and 48 `Annotations` | 97 |
| `DayNight/winter-art/` | This folder: the generator, validators and normalizers | |
| `DayNight/` | The day/night scripts, shared with the other seasons | |

- **The other 23 hours aren't in git.** [`../generate.sh`](../README.md) builds them into
  `dist/`, from `1200` and `Annotations`, and runs this folder's normalizers on them.
- **`NaturalWonders.pcx`.** The copy in `Art/Districts/Winter/1200/` is separate, earlier
  work. It isn't part of this set, and the tools leave it alone, except `nw_pines.py`, which
  matched Moraine Lake's pines to the terrain's pine forests (see
  [Natural wonder pines](#natural-wonder-pines-nw_pinespy)).
- **Instafluff_Scenario.** The scenario repo carries its own installed copies, committed there
  as `d9d1f37`. They are the same files plus 4 scenario-only districts: `SolarFarm`,
  `TechnologyPark`, `WondersCustom` and `WondersCustomTall`. The scenario keeps its city
  annotations as `Winter/1200/<name>_lights.PCX` rather than in `Annotations/`.
- **Base game install.** Installed into `C3X_R28` and the scenario on 2026-12-02. To install
  now, build a release with `../generate.sh` and copy its `DayNight` and `Districts` folders
  into the game's `Art`.

Previews (stock on top, winter below, on real Winter terrain):

| | |
|---|---|
| [Cities at noon](previews/cities_noon.png) | [Walled cities at noon](previews/walled_cities_noon.png) |
| [Cities, 03:00 to 23:00](previews/cities_day_cycle.png) | [Districts, across the day](previews/districts_day_cycle.png) |

## Regenerating

Use this to change the snow, or to rebuild from a C3X release whose stock art changed.

**Setup**

```bash
cd DayNight/winter-art
export PY=$PWD/../.venv/bin/python                     # see ../README.md for setting it up
export C3X_STOCK_ART=/path/to/unzipped/C3X_R28/Art     # untouched stock art from the release zip
```

- **Stock art.** Use the `Art` folder straight from the release zip, not an installed copy:
  the snow is painted onto those originals.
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

**Terrain buildings**

```bash
$PY terrain.py work/terrain                            # + work/terrain/_preview/TerrainBuildings.png
```

This needs neither `C3X_STOCK_ART` nor a staging run. It reads Summer's
`TerrainBuildings.PCX`, which is the untouched Conquests original, and checks both
transparency masks itself. Its night lights come from Summer's `TerrainBuildings_lights.PCX`,
which still fits because no sprite moves.

**Natural wonder pines**

```bash
git -C ../.. show 888014f:Art/Districts/Winter/1200/NaturalWonders.pcx > work/NaturalWonders_orig.pcx
$PY nw_pines.py work/NaturalWonders_orig.pcx work/nw   # Moraine Lake; name wonders to do others
```

Run it once, on the sheet from before the fix: on its own output it nudges about 1,700 more
pixels, because colours snap to the palette. The scenario's copy of the sheet differs slightly,
so it gets its own run, on the scenario's sheet from before the fix.

**Publishing the result**

- **Base set.** Copy the staged files in `1200` and `Annotations` over the ones in
  `Art/DayNight/Winter` (cities) or `Art/Districts/Winter`, and `work/terrain/TerrainBuildings.PCX`
  into `Art/DayNight/Winter/1200`. Copy files, not whole folders:
  `Art/DayNight/Winter/1200` also holds the terrain. The hour folders aren't needed:
  `SEASONS=Winter bash ../generate.sh` makes the same ones in `dist/`. The scenario-only
  sheets belong in the scenario repo, not here.
- **Check before committing.** After that build, run `$PY dvalidate.py ../../dist/Districts/Winter`
  (it skips the sheets that come from Summer), and `strict_validate.py ../../Art/DayNight/Winter/1200`
  with the 10 city names.

**Verified 2026-12-02.** Run from this folder against the stock R28 art, every step above
reproduced the committed files byte for byte: all 1474 base files and the 4 scenario-only
sheets.

**Rechecked 2026-12-12**, after the day/night scripts moved here from C3X. From the committed
`1200` and `Annotations`, `stage_run.sh` and the normalizers rebuilt all 230 city and 1127
district hour files byte for byte, and so did `generate.sh` plus the normalizers for 0300.

**Noon anchor, 2026-12-12.** The day hours 0700–1700 were rebuilt the same way with
`NOON_ANCHOR="yes"` (see [`..`](../README.md#changes-from-c3xs-copy)), so no
hour is brighter than 1200. Only their palettes changed; every pixel index is the same. `1200`
and the night hours are unchanged, and a rebuilt 0300 still matches byte for byte.

**Golden dawn and rose sunset, 2026-12-13.** `generate.sh` also passes `--dawn-gold 1
--sunset-glow 1` now (see [`..`](../README.md#changes-from-c3xs-copy)). `stage_run.sh` and
`dryrun.sh` leave both off unless `DAWN_GOLD` and `SUNSET_GLOW` are set, as with `NOON_ANCHOR`.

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
- **Left alone.** `NaturalWonders` (it has its own winter art; only Moraine Lake's pines were
  matched, by `nw_pines.py`), `WindFarm` (an empty sheet) and the template files.

### Terrain buildings (`terrain.py`)

`TerrainBuildings.PCX` holds 4×4 cells of 128×64. From left to right the columns are the
fortress, the camp (colony), odd cells and the barricade; the fortress, camp and barricade
have one row per era. The odd cells are the barbarian camp, the mine, an empty cell and a
barbed-wire ring that C3X doesn't use. Each cell is snowed
on its own with the city model and its era's settings, so any cell can have its own settings
(`terrain.CELLS`). The sheet gets one palette.

- **Moats.** The castle and star-fort moats are recoloured to Winter water, as the canals are.
- **The modern bunker.** Its green dome isn't grass: snow settles on its lit top and the sides
  keep their colour.
- **Barbed wire.** Thin or light-grey pixels in the wire cells get only frost, and are darkened
  so they still read on snow. The green tank traps keep their paint.
- **The modern camp's crane** stays yellow, with a dusting (`keep_yellow`).

### Natural wonder pines (`nw_pines.py`)

The Winter natural wonders were painted apart from the Winter terrain, and Moraine Lake shaded
the snow on its pines a bluer, more violet grey than the terrain's pine forests. At noon that
only reads as cold shade. But the golden dawn keeps blue-leaning colours blue, so at 0700 those
pines stayed indigo while the forests around them turned warm. On the sheet, 10.7% of the tile stayed
blue at 0700, against 5.5% of the terrain's pines.

`nw_pines.py` pulls each cool pixel toward the terrain pines' mean colour at the same brightness,
by as much as it is more than 10 away (RGB distance), and keeps its luma. Lake water and warm rock
are left alone, and so are the other wonders: new colours snap to the sheet's existing palette.
Afterwards 5.4% of the tile stays blue at 0700. Run on 2026-12-13, for Moraine Lake only.
Zhangjiajie (24%), Yellowstone, Angel Falls and Yosemite have bluer pines too, and take the
same command with their names.

## How the hours are made

`stage_run.sh <season dir>` repeats [`../generate.sh`](../README.md) →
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

**The quantiser fix.** `DayNight/` holds C3X's DayNight scripts with this change, among others.
`civ3_city_lights.py`'s `save_with_palette_and_magic` quantises only opaque pixels, into
0–253. Upstream quantises to 256 colours and only pins magenta, so about 20 opaque pixels per
file land on 254. That bug is still in C3X's own copy, and today's stock Summer, Fall and Spring
night files show it.

**Pipeline check.** `dryrun.sh` runs one hour the same way. Fed the stock art and
annotations, the pipeline reproduces the shipped Winter day hours index for index. The shipped
hours were made without the noon anchor or the dawn and sunset glows, so run this check with
`NOON_ANCHOR=no` and without `DAWN_GOLD` or `SUNSET_GLOW`. Night hours
differ only by quantiser noise and that bug.

**Notes**

- **`stage_run.sh` or `generate.sh`.** `stage_run.sh` works on a staging folder under `work/`,
  before anything is published to `Art/`. Once it is, `generate.sh` builds the same hours,
  normalizers included.
- **Older copies of `civ3_day_night.py`.** Some older copies glob `*.pcx` case-sensitively and
  silently skip the uppercase `.PCX` city files. Use the copy in `DayNight/` (the
  default), or another through `DNS=… ./stage_run.sh`.
- **Not included.** `DESTROY.PCX` (ruins) isn't in this set; it could go through the same
  generator.

## Files

| File | What |
|---|---|
| `paths.py` | Every location the tools use: `C3X_STOCK_ART`, `SCENARIO_STOCK_ART`, `WINTER_WORK`, this repo's `Art` |
| `winterize.py`, `wlib.py` | The snow model and shared helpers |
| `civ3pcx.py` | Palette building, quantisation, the PCX writer and basic checks |
| `build.py`, `annot.py`, `strict_validate.py`, `normalize_hours.py` | Cities |
| `districts.py`, `dannot.py`, `dvalidate.py`, `dnormalize.py` | Districts (per-sheet settings live in `districts.CONF`) |
| `terrain.py` | Terrain buildings (per-cell settings live in `terrain.CELLS`) |
| `nw_pines.py` | Natural wonder pines, matched to the terrain's pine forests |
| `stage_run.sh`, `dryrun.sh` | Run the day/night scripts in `..` on one season |
| `preview.py`, `sheets.py`, `cycle_sheet.py`, `zoom.py`, `dpreview.py`, `dmosaic.py`, `dcycle.py` | Previews |
