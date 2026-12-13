# C3X_Districts_Art

Art for C3X's districts, seasonal cycle and day/night cycle, and the scripts that build the
game's art from it. `Art/` and `DayNight/` are laid out like the same folders in C3X.

| Folder | What |
|---|---|
| `Art/DayNight/<Season>/` | Each season's terrain and city sheets at noon (`1200`), and the light `Annotations` that say where the night lights go |
| `Art/Districts/<Season>/` | The same for the district sheets, plus the district buttons and icons |
| `Art-dev/` | Working files: PNG canvases and layers, the Winter Terrain mod it started from, animations |
| [`DayNight/`](DayNight/README.md) | Builds every hour of every season into `dist/` and zips the release |
| [`DayNight/winter-art/`](DayNight/winter-art/README.md) | Snow for the Winter cities, districts and terrain buildings |
| `dist/` | What `DayNight/generate.sh` builds. Git ignores it. |

A season can leave sheets out of its `1200`: the release build takes those from Summer. The
Fall and Spring districts are all Summer's, for example, while Winter has its own snowy
terrain, cities and most of its districts.

## Making a release

```bash
cd DayNight
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt    # once
bash generate.sh
```

This writes `dist/DayNight`, `dist/Districts` and a zip of both for players. They copy the two
folders into their C3X folder's `Art/`. [`DayNight/README.md`](DayNight/README.md) has the
details, including how to rebuild just one season or hour while tuning.
