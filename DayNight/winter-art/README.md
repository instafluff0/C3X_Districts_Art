# Winter cities and districts

Snow-covered versions of C3X's Winter day/night art for the city sheets, the district sheets
the terrain buildings (forts, camps, the mine, barricades) and the goody huts. Every file is a
strict Civ3 PCX.

| Path (from the repo root) | What | Files |
|---|---|---|
| `Art/DayNight/Winter/` | The 10 city sheets (`rAMER rASIAN rEURO rMIDEAST rROMAN`, `AMERWALL … ROMANWALL`), `TerrainBuildings.PCX` and `goodyhuts.pcx` in `1200`, and the cities' 10 `Annotations`. `1200` also holds the Winter terrain. | 22 |
| `Art/Districts/Winter/` | 49 district sheets in `1200`, and 48 `Annotations` | 97 |
| `DayNight/winter-art/` | This folder: the generator, validators and normalizers | |
| `DayNight/` | The day/night scripts, shared with the other seasons | |

- **Winter terrain.** The land sheets in `Art/DayNight/Winter/1200` are as painted, except
  plains and desert: `land_texture.py` made the plains a step more beige and laid faint stones
  on the desert (see [Plains, desert and tundra](#plains-desert-and-tundra-land_texturepy)).
- **The other 23 hours aren't in git.** [`../generate.sh`](../README.md) builds them into
  `dist/`, from `1200` and `Annotations`, and runs this folder's normalizers on them.
- **`NaturalWonders.pcx`.** The copy in `Art/Districts/Winter/1200/` has its own winter art,
  apart from this set, and the tools leave it alone except `nw_pines.py`, which matches some
  wonders' snowy trees to the terrain's, and `nw_fringe.py`, which cleans pink and green dots
  off their outlines (see [Natural wonders](#natural-wonders-nw_pinespy)).
  Since 2026-12-15 it is the same file as Instafluff_Scenario's.
- **Instafluff_Scenario.** The scenario repo carries its own installed copies, committed there
  as `d9d1f37`. They are the same files plus 4 scenario-only districts: `SolarFarm`,
  `TechnologyPark`, `WondersCustom` and `WondersCustomTall`. The scenario keeps its city
  annotations as `Winter/1200/<name>_lights.PCX` rather than in `Annotations/`.
- **Scenario resources.** Instafluff_Scenario has its own, bigger `resources.pcx` (19 extra
  resources), so this repo's Winter sheet never reached it: until 2026-12-15 its Winter
  resources were Summer's. `resources.py` makes its Winter sheet (see
  [Scenario resources](#scenario-resources-resourcespy)).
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

**Goody huts**

```bash
$PY huts.py work/huts                                  # + work/huts/_preview/goodyhuts.png
```

Like `terrain.py`, it reads Summer's `goodyhuts.pcx`, the untouched Conquests original, and its
night lights come from Summer's `goodyhuts_lights.pcx`.

**Natural wonders**

```bash
git -C path/to/Instafluff_Scenario show 41ee1eb:Art/Districts/Winter/1200/NaturalWonders.pcx > work/NaturalWonders_orig.pcx
$PY nw_pines.py work/NaturalWonders_orig.pcx work/nw "Moraine Lake" "Tropical Rainforest" \
    Zhangjiajie Yellowstone "Angel Falls" Yosemite
$PY nw_fringe.py work/nw/NaturalWonders.pcx work/nw_fringe
```

`work/nw_fringe/NaturalWonders.pcx` is the committed sheet, byte for byte, here and in the
scenario. Run the steps once, in this order, on the sheet from before the fixes: on its own
output `nw_pines.py` nudges more pixels, because colours snap to the palette. The sheet starts from the scenario's copy because the copy this repo had before
2026-12-15 drew purple in game (see [Natural wonders](#natural-wonders-nw_pinespy)).

**Plains, desert and tundra**

```bash
mkdir -p work/painted
for n in xpgc xdgc xdpc xdgp xtgc lxpgc lxdgc lxdpc lxdgp lxtgc \
         "irrigation PLAINS" "irrigation DESETT" "irrigation TUNDRA"; do
  git -C ../.. show "888014f:Art/DayNight/Winter/1200/$n.pcx" > "work/painted/$n.pcx"
done
$PY land_texture.py work/painted work/land
```

This rebuilds the 13 committed sheets byte for byte from the sheets as painted. Copy them into
`Art/DayNight/Winter/1200`. Run it on the painted sheets only: on its own output it would
strengthen the plains again and lay a second set of stones.

**Scenario resources**

```bash
S=<Instafluff_Scenario folder>
R=work/res_stage/scen
mkdir -p $R/1200 $R/Annotations
cp ../../Art/DayNight/Winter/Annotations/*_lights.PCX $R/Annotations/   # stage_run.sh needs some
$PY resources.py "$S/Art/DayNight/Summer/1200/resources.pcx" $R/1200/resources.pcx
PY=$PY bash stage_run.sh $R
```

Then copy each hour's `resources.pcx` into the scenario's `Art/DayNight/Winter/<hour>/`, or
make all of the scenario's hours at once as below. The sheet and its hours belong to the
scenario, not this repo: the extra icons only exist there.
`stage_run.sh` takes `generate.sh`'s settings, and run on this repo's Winter sheet the same way
it rebuilds the release's 24 Winter `resources.pcx` hours byte for byte. Run `resources.py`
again whenever the scenario's resources change.

**The scenario's own hours**

The scenario's Winter hour folders also hold sheets that aren't in the release, or differ from
it. Its volcanoes have their own night glows (its `Volcanos*_lights.pcx`), its resources are its
own, and it has `FogOfWar`, `Territory`, `StartLoc` and five extra districts: `SolarFarm`,
`TechnologyPark`, `WindFarm`, `WondersCustom` and `WondersCustomTall`. Whenever the day/night
settings change, remake all of its Winter hours from its own `1200`:

```bash
S=<Instafluff_Scenario folder>/Art
T=work/scen_hours; mkdir -p $T/dn/Annotations $T/ds
cp -R "$S/DayNight/Winter/1200" $T/dn/ && mv $T/dn/1200/*_lights.* $T/dn/Annotations/
cp -R "$S/Districts/Winter/1200" "$S/Districts/Winter/Annotations" $T/ds/
PY=$PY ./stage_run.sh $T/dn && $PY normalize_hours.py $T/dn
PY=$PY ./stage_run.sh $T/ds
$PY dnormalize.py $T/ds <every sheet in ../../Art/Districts/Winter/1200 but NaturalWonders> \
  SolarFarm TechnologyPark WindFarm WondersCustom WondersCustomTall
```

Then copy every hour folder's files over the scenario's, except the three `*template*` sheets.
The game doesn't use those; they date from June and `dnormalize.py` can't write
`_template_natural_wonders.pcx`. The scenario keeps its terrain annotations in `1200`, hence the
`mv`. Every sheet the release also has comes out the same as the release's, apart from the
volcanoes' night hours and `resources.pcx`.

Run with the settings of the time on 2026-12-17, this rebuilt the scenario's installed 1800
byte for byte: all 70 terrain files and the 49 districts it shares with the release. The five
extra districts matched pixel for pixel and colour for colour. Their 1800 files hadn't been
normalized, so only the header and palette entry 254 differed. At 0100, 0200 and 2400, 14
terrain sheets and `WindFarm` were still June's, made with C3X's older scripts. Remade the same
day with the softer Winter evening, all 1888 changed files were installed, and after the
plains irrigation fix another 444 plus the new `1200/irrigation PLAINS.pcx`.

**Publishing the result**

- **Base set.** Copy the staged files in `1200` and `Annotations` over the ones in
  `Art/DayNight/Winter` (cities) or `Art/Districts/Winter`, and `work/terrain/TerrainBuildings.PCX`
  and `work/huts/goodyhuts.pcx` into `Art/DayNight/Winter/1200`. Copy files, not whole folders:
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

**Softer Winter evening, 2026-12-17.** `generate.sh` builds Winter with less evening red and
with the snow's shading kept at twilight (`WINTER_EVENING`, `WINTER_SNOW_SHADING`; see
[`..`](../README.md#changes-from-c3xs-copy)). `stage_run.sh` takes the same Winter settings,
and its snow shading measures the snow on this repo's Summer + Winter terrain `1200`, as
`generate.sh` does (`ART=` points it at another `Art` folder). So a staged sheet still comes out
the same as the release's. `dryrun.sh` leaves both off: it checks the pipeline against the stock
art.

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
- **Left alone.** `NaturalWonders` (it has its own winter art; only some wonders' trees are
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

### Goody huts (`huts.py`)

`goodyhuts.pcx` holds 3×3 cells of 128×64, 8 of them used: villages of round thatched huts on a
patch of grass. Until 2026-12-15 Winter used Summer's huts. Each cell is now snowed on its own
with the city model and the ancient era's settings, except for how much snow the roofs take.

A goody hut is something to find on the map, so it has to stay easy to spot. In summer the
yellow-green grass around the huts does most of that; in winter it turns to snow, as around the
cities. With an ancient city's roofs (snow on 86% of the thatch) the huts went nearly white and
hard to find. So snow lies only on the roofs' edges and a little on their tops (`warm_cov`,
`flat_cov` and `neutral_cov` of 0.15, 0.15 and 0.10), and the thatch keeps its colour.

Checked in game on 2026-12-15 at noon, 0700, 1700 and 2200, with huts placed around Kyoto in a
copy of an Instafluff_Scenario save, against stronger snow (0.86, 0.45 and 0.25 on the thatch).
The huts read as thatch under snow in the golden dawn and the rose sunset, and their fires
still light at night.

### Plains, desert and tundra (`land_texture.py`)

The Winter land is one bright snowfield, with grassland a faint blue and plains a faint
pinkish beige. The desert was the brightest and flattest of all (92% of a desert tile above L 97,
the same white as tundra), so it glared, and the plains were hard to pick out. Stronger colour
for each land type was tried and turned down: it made the snowfield look odd. This changes only
plains, desert and tundra, and keeps them a snowfield.

- **Plains.** Each plains pixel's difference from the white snow is doubled in lightness, and
  multiplied by 2.5 on the warm side of its colour. The blue flecks painted into the plains keep
  their colour.
- **Desert.** Its lightness drops by 1.5. Many small stones show faintly through the snow, each
  blended 30% over it: warm grey-brown, reddish or slate, lit on top, some with a cap of snow,
  each with a blue snow shadow. Grains of grit lie around them. Both gather in loose patches.
  The positions are random but fixed, seeded by each sheet's name. Stones sit only where the
  whole stone is inside the tile and on desert, so none is cut at a tile's edge, and a large
  desert shows no grid or repeats.
- **Tundra.** It was the same flat white as the desert. Now it is a little greyer all over
  (L −2.5), and more so in soft blue-grey patches (up to L −9 and b −3.5 more). The patches are
  Summer tundra's own light and dark, a few to about 15 px across. Every open tundra square on
  the map is drawn with the same tile, so random patches repeated as the same blobs on every
  square; Summer's pattern was painted to hide that, and joins up across tiles.
- **Irrigation.** The irrigation fields get their ground's colour change, and no stones. On
  the plains sheet only the fields' snow does: the canals' grey banks and shadows keep their
  painted colour, and the change fades in between L 80 and 90 (`PLAINS_IRR_L0`, `_L1`). Until
  2026-12-17 the whole field got it. The banks (L 63–80, darker than any plains pixel, which
  start at L 89) had their difference from the snow doubled, which turned about 1,800 pixels
  near-black (down to L 28) and made irrigated plains look dirty. The snow shading measures
  every Winter terrain noon sheet, this one too, so the fix also nudged 402 other files at
  0300–0600 and 1700–2100. Their night lights are re-quantised, so lit pixels in about 1% of a
  sheet changed colour. That is noise, not a visible change.

Land types come from Summer's sheet of the same name, as for every Winter land sheet. Means of
the pure tiles, in Lab:

| | Grassland | Plains | Desert | Tundra | Plains to grassland / desert |
|---|---|---|---|---|---|
| As painted | 93.7, −0.5, −7.4 | 94.8, 1.2, −1.7 | 98.7, −0.1, −0.9 | 98.7, −0.1, −0.9 | 6.1 / 4.2 |
| Now | unchanged | 90.8, 3.4, −1.3 | 96.8, −0.1, −0.7 | 94.3, −0.1, −1.8 | 7.8 / 7.0 |

The share of a desert tile above L 97 fell from 92% to 68%, and of a tundra tile from 90% to 8%.
Tundra and desert are close in mean colour; they differ by their texture: soft grey patches
against small stones. Plains and desert were made on 2026-12-15, tundra later that day. All
three were checked in game on Instafluff_Scenario at noon, 0700, 1700 and 2200. The stones and
patches stay faint in the golden dawn and the rose sunset, and almost vanish at night. The 555
AD save has no explored tundra, so it was checked in a copy with the tundra north of the
explored land revealed.

### Natural wonders (`nw_pines.py`)

The Winter natural wonders were painted apart from the Winter terrain, and some shaded the snow
on their trees a bluer, more violet grey than the terrain's. At noon that only reads as cold
shade. But the golden dawn keeps blue-leaning colours blue, so at 0700 those trees stayed indigo
while the forests and jungle around them turned warm.

`nw_pines.py` matches each named wonder to the terrain it stands among. The two whose C3X
terrain is jungle go to the jungle (the first four rows of `grassland forests.pcx`), the others
to the pine forests (its last two rows). Each cool pixel is pulled toward that terrain's mean
colour at the same brightness, by as much as it is more than the wonder's tolerance away (RGB
distance), and keeps its luma. Lake water, warm rock and purple index-38 pixels are left alone,
and so are the other wonders: new colours snap to the sheet's existing palette.

Share of each tile that stays blue at 0700 (blue above red by more than 12, lake water left
out), against the terrain's own:

| Wonder | Matched to | Tolerance | Before | After |
|---|---|---|---|---|
| Tropical Rainforest | Jungle (0.9%) | 0, all the way | 26.1% | 4.9% |
| Zhangjiajie | Jungle (0.9%) | 4 | 23.9% | 5.4% |
| Yellowstone | Pine forests (5.5%) | 10 | 10.9% | 6.0% |
| Moraine Lake | Pine forests (5.5%) | 10 | 10.7% | 5.4% |
| Angel Falls | Pine forests (5.5%) | 10 | 9.7% | 4.6% |
| Yosemite | Pine forests (5.5%) | 10 | 7.4% | 4.0% |

Moraine Lake was matched on 2026-12-13, the other five on 2026-12-15. The rest stay at or
under 5.5% (the mountains, Wadi Rum and Delicate Arch at 0.6–2.5%), except Great Barrier Reef
(15.5%) and Ha Long Bay (9.3%), which stand in water that is blue at dawn too. The jungle
wonders were checked in game at noon and 0700, among real jungle, in a copy of an
Instafluff_Scenario save with both moved onto jungle tiles. The rainforest can't get closer
than 4.9%: the palette has no greyer colours to snap to.

**Purple in the old copy.** Until 2026-12-15 this repo's copy of the sheet (and so the
release) had purple (`#9B38D5`, index 38) where 8 wonders' cells should be transparent, mostly
stripes along their edges (Lofoten Skerries, Moraine Lake, Wadi Rum, Kilimanjaro and 4 smaller),
and a solid purple background behind the Tropical Rainforest. C3X draws index 38 like any other
colour: in game, Moraine Lake had a purple bar down its right edge. Instafluff_Scenario's copy
had the same art with those pixels transparent, so this repo now uses the scenario's copy. Its
last 17 purple pixels, on the edges of Great Barrier Reef's floes and Mount Everest, were part of
the outline fringe below, and are repainted: the sheet has no `#9B38D5` left.

**Pink and green outline dots (`nw_fringe.py`).** The Winter wonders were painted with soft
edges over a magenta or green background, and the conversion to an indexed PCX kept the blend:
along many outlines, pixels were part art and part `#FF00FF` or `#00FF00`, and showed on the map
as purplish-pink and green dots. Inside the wonders 0.74% of pixels are that pink (min(R,B) − G
above 20), the painting's own lilac shading, but on the outline it was 11.3%; green (G −
max(R,B) above 10) was 0.08% inside and 4.4% on the outline. Summer's sheet has neither.

A fringe pixel is an opaque pixel at most 2 px from transparency that is pinker than the art
next to it by more than 15, or greener by more than 8. The art next to it is the median of the
clean opaque pixels around it. Each is un-mixed: written as a·N + b·K of that neighbour colour N
and the key colour K by least squares, it becomes N's colour at the brightness a / (1 − b)
gives, so a dark outline stays dark. That repaints 1,029 pink and 292 green pixels, most on
Geirangerfjord (213), Lofoten Skerries (178), Great Barrier Reef (115), Wadi Rum (94) and
Zhangjiajie (90). The outline's pink share is now 0.28%, under the inside's, and no green is
left. Transparency and every other pixel are unchanged. New colours snap to the clean pixels'
palette within 6, and the rest take the palette slots only the fringe used, slot 38 included.

Made on 2026-12-15 and checked in game at noon, 0700 and 2200 around Zhangjiajie, the
rainforest and Moraine Lake (the test save from the jungle wonders). Close up, Zhangjiajie's
pink tips and a green streak are gone; at map scale the outlines simply read as snow.

### Scenario resources (`resources.py`)

Instafluff_Scenario's `resources.pcx` is 300×400: the 26 standard icons, then 19 of its own, 17 in use
(fossils, films, music, glassware, the Spartan, stone, copper, hardwood, crabs, niter, rum,
bison and others). The aim in winter is only that the icons blend into the snow a little; they
must stay easy to spot, so nothing is buried in snow.

- **The 26 standard icons** become this repo's Winter ones. `resources.py` first checks that
  each is pixel for pixel the standard Summer icon.
- **The extras** get the same change as those 26, fitted over all their pixels in Lab:
  lightness kept, colour muted to about a third and a little cooler
  (a′ = 0.38 a − 0.07 b + 0.9, b′ = −0.09 a + 0.42 b − 2.2). Since lightness doesn't change,
  every icon keeps its shading and outline.
- Transparency and the cell borders (index 254) don't change. The borders keep the sheet's own
  colour there, not `#00FF00`, so the hours' green removal leaves them alone, as in the
  standard sheets.

Made on 2026-12-15 and checked in game at noon, 0700, 1700 and 2200, around Kyoto, in a copy of
an Instafluff_Scenario save with the 17 extra resources placed on explored land. The Spartan,
stone, copper, crab and bison showed (the others need techs Japan doesn't have in 555 AD).
They blend in without fading, through the golden dawn, the rose sunset and the night.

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
| `huts.py` | Goody huts: snow on the ground, the thatch keeps its colour |
| `land_texture.py` | Winter plains a step more beige, faint stones on the desert, mottled grey tundra |
| `nw_pines.py` | Natural wonders' snowy trees, matched to the terrain's pine forests or jungle |
| `nw_fringe.py` | Natural wonders: pink and green dots cleaned off the outlines |
| `resources.py` | Instafluff_Scenario's Winter resources: the 26 Winter icons, and its extras muted the same way |
| `stage_run.sh`, `dryrun.sh` | Run the day/night scripts in `..` on one season |
| `preview.py`, `sheets.py`, `cycle_sheet.py`, `zoom.py`, `dpreview.py`, `dmosaic.py`, `dcycle.py` | Previews |
