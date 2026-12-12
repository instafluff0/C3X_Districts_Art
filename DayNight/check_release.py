"""Check a built release before it's zipped: every season and hour has every file C3X loads.

usage: check_release.py <dist folder>

C3X falls back to the base game art when any file for the current season and hour fails to load,
so one missing file breaks the whole cycle. For each of the 4 seasons and 24 hours this checks:
  * DayNight/<Season>/<hour> has every sheet C3X's loader reads (LOADED, below) and the same
    sheets as the season's 1200
  * Districts/<Season>/<hour> has the same sheets as the season's 1200, which has at least
    every sheet in Summer's 1200
  * every sheet is an 8-bit, single-plane, RLE PCX
  * no *_lights.pcx annotation copies are left over
Needs only the Python standard library.
"""
import os
import sys

SEASONS = ["Summer", "Fall", "Winter", "Spring"]
HOURS = [f"{h:02d}00" for h in range(1, 25)]

# What load_day_night_hour_and_season_images() in C3X's source/injected_code.c reads from
# Art/DayNight/<Season>/<hour>/ (C3X 52aaac6). Update this if C3X starts loading more sheets.
LOADED = {n.lower() for n in [
    "xtgc.pcx", "xpgc.pcx", "xdgc.pcx", "xdpc.pcx", "xdgp.pcx", "xggc.pcx", "wCSO.pcx",
    "wSSS.pcx", "wOOO.pcx", "lxtgc.pcx", "lxpgc.pcx", "lxdgc.pcx", "lxdpc.pcx", "lxdgp.pcx",
    "lxggc.pcx", "lwCSO.pcx", "lwSSS.pcx", "lwOOO.pcx", "polarICEcaps-final.pcx", "xhills.pcx",
    "hill forests.pcx", "hill jungle.pcx", "LMHills.pcx", "floodplains.pcx", "deltaRivers.pcx",
    "mtnRivers.pcx", "waterfalls.pcx", "irrigation DESETT.pcx", "irrigation PLAINS.pcx",
    "irrigation.pcx", "irrigation TUNDRA.pcx", "Volcanos.pcx", "Volcanos forests.pcx",
    "Volcanos jungles.pcx", "Volcanos-snow.pcx", "marsh.pcx", "LMMountains.pcx", "Mountains.pcx",
    "mountain forests.pcx", "mountain jungles.pcx", "Mountains-snow.pcx", "roads.pcx",
    "railroads.pcx", "LMForests.pcx", "grassland forests.pcx", "plains forests.pcx",
    "tundra forests.pcx", "landmark_terrain.pcx", "tnt.pcx", "goodyhuts.pcx",
    "TerrainBuildings.pcx", "pollution.pcx", "craters.pcx", "x_airfields and detect.pcx",
    "x_victory.pcx", "resources.pcx", "rAMER.pcx", "rEURO.pcx", "rROMAN.pcx", "rMIDEAST.pcx",
    "rASIAN.pcx", "AMERWALL.pcx", "EUROWALL.pcx", "ROMANWALL.pcx", "MIDEASTWALL.pcx",
    "ASIANWALL.pcx", "DESTROY.pcx",
]}


def sheets(folder):
    """Lower-case name -> path of the .pcx files in folder (none if it doesn't exist)."""
    if not os.path.isdir(folder):
        return {}
    return {n.lower(): os.path.join(folder, n) for n in os.listdir(folder) if n.lower().endswith(".pcx")}


def pcx_problem(path):
    with open(path, "rb") as f:
        h = f.read(128)
    if len(h) < 128 or h[0] != 0x0A or h[2] != 1 or h[3] != 8 or h[65] != 1:
        return "not an 8-bit, single-plane, RLE PCX"
    return None


def main(dist):
    errors, n_files = [], 0
    summer_districts = sheets(os.path.join(dist, "Districts", "Summer", "1200"))
    for kind in ("DayNight", "Districts"):
        for season in SEASONS:
            base = os.path.join(dist, kind, season)
            noon = sheets(os.path.join(base, "1200"))
            if not noon:
                errors.append(f"{kind}/{season}/1200 is missing or empty")
                continue
            if kind == "DayNight":
                missing = LOADED - set(noon)
                if missing:
                    errors.append(f"{kind}/{season}/1200 lacks {sorted(missing)}")
            else:
                missing = set(summer_districts) - set(noon)
                if missing:
                    errors.append(f"{kind}/{season}/1200 lacks Summer's {sorted(missing)}")
            for hour in HOURS:
                have = sheets(os.path.join(base, hour))
                lights = sorted(n for n in have if n.endswith("_lights.pcx"))
                if lights:
                    errors.append(f"{kind}/{season}/{hour} has leftover annotations {lights[:3]}")
                missing, extra = set(noon) - set(have), set(have) - set(noon) - set(lights)
                if missing:
                    errors.append(f"{kind}/{season}/{hour} lacks {sorted(missing)[:5]} ({len(missing)} in all)")
                if extra:
                    errors.append(f"{kind}/{season}/{hour} has sheets 1200 doesn't: {sorted(extra)[:5]}")
                for name, path in have.items():
                    if name in lights:
                        continue
                    problem = pcx_problem(path)
                    if problem:
                        errors.append(f"{kind}/{season}/{hour}/{os.path.basename(path)}: {problem}")
                    n_files += 1
    if errors:
        print(f"Release check FAILED ({len(errors)} problems):")
        for e in errors[:40]:
            print("  " + e)
        sys.exit(1)
    print(f"Release check passed: {n_files} sheets in 4 seasons x 24 hours, nothing missing.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
