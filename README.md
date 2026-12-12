# C3X_Districts_Art

Art sources for C3X's districts, seasons and day/night cycle, and the tools that build the game's
art from them.

| Folder | What | Game folder |
|---|---|---|
| `Art-dev/VanillaTerrain/<Season>/` | Each season's terrain and city sheets (`1200`) and light `Annotations` | `Art/DayNight/<Season>` |
| `Art-dev/Districts/<Season>/` | District light annotations (Summer) and the snowy Winter districts | `Art/Districts/<Season>` |
| `Art-dev/Districts-dev/` | Working files for the district sheets | |
| `Art-dev/NewTerrain/`, `Art-dev/Animations/` | Other art in progress | |
| [`tools/daynight/`](tools/daynight/README.md) | Builds every hour of the day/night art, for every season | |
| [`tools/winter-art/`](tools/winter-art/README.md) | Snow for the Winter cities and districts, and its installer | |

The Summer district sheets (`Art/Districts/Summer/1200`) and the district buttons ship with C3X
itself, so the finished files live in the C3X repo.

## Winter cities and districts

Snow-covered Winter day/night art for the C3X city and district sheets, every hour, is in
`Art-dev/VanillaTerrain/Winter` (the cities, next to the Winter terrain) and
`Art-dev/Districts/Winter`. To install it after a C3X upgrade, or to regenerate it, see
[tools/winter-art/README.md](tools/winter-art/README.md).
