"""Where the winter-art tools read and write. Nothing here points at a particular machine.

  ART_DEV             Art-dev/ in this repo: the finished winter art (what install.py copies).
                      art_dev(rel) gives the file there for a path under the game's Art/:
                      DayNight/... is in Art-dev/VanillaTerrain/..., Districts/... in Art-dev/Districts/...
  DAYNIGHT_SCRIPTS    tools/daynight: the day/night generator scripts
  WORK                scratch space for builds, staging runs, previews and install backups;
                      tools/winter-art/work by default (git-ignored), or $WINTER_WORK
  STOCK_ART           $C3X_STOCK_ART: the Art folder of an untouched C3X R28 install, e.g.
                      C3X_R28/Art unpacked from the release zip. The snow is painted onto these
                      originals, and the previews use its terrain tiles.
  SCENARIO_STOCK_ART  $SCENARIO_STOCK_ART: Instafluff_Scenario's Art folder from before the winter
                      art (scenario commit 7646fd4). Only needed for the 4 district sheets that
                      exist only in the scenario; without it those are skipped.

STOCK_ART, DN and SCENARIO_STOCK_ART are looked up on first use, so tools that don't need them
(install.py, the normalizers) run without the settings.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
ART_DEV = os.path.join(REPO, "Art-dev")
DAYNIGHT_SCRIPTS = os.path.join(REPO, "tools", "daynight")
WORK = os.path.abspath(os.path.expanduser(os.environ.get("WINTER_WORK") or os.path.join(HERE, "work")))

# The game's Art/<folder> -> the Art-dev folder that holds its sources
_ART_DEV_FOLDERS = {"DayNight": "VanillaTerrain", "Districts": "Districts"}


def art_dev(rel):
    """The Art-dev file for rel, a path under the game's Art/ such as DayNight/Winter/0100/rAMER.PCX."""
    top, rest = rel.split("/", 1)
    return os.path.join(ART_DEV, _ART_DEV_FOLDERS[top], rest)


_HELP = {
    "C3X_STOCK_ART": "the Art folder of an untouched C3X R28 install (see tools/winter-art/README.md)",
    "SCENARIO_STOCK_ART": "Instafluff_Scenario's Art folder before the winter art (see tools/winter-art/README.md)",
}


def _dir(var, required):
    v = os.environ.get(var)
    if not v:
        if required:
            raise SystemExit(f"Set {var} to {_HELP[var]}.")
        return None
    v = os.path.abspath(os.path.expanduser(v))
    if not os.path.isdir(v):
        raise SystemExit(f"{var}={v} is not a folder.")
    return v


def __getattr__(name):
    if name == "STOCK_ART":
        return _dir("C3X_STOCK_ART", True)
    if name == "DN":                      # stock Art/DayNight (city sheets, terrain tiles)
        return os.path.join(_dir("C3X_STOCK_ART", True), "DayNight")
    if name == "SCENARIO_STOCK_ART":
        return _dir("SCENARIO_STOCK_ART", False)
    raise AttributeError(name)


def safe_out(out_dir):
    """Refuse output folders inside a game's Art tree or the stock art; return the absolute path.
    (This repo may itself live inside Conquests/, so only <mod>/Art/{DayNight,Districts} count.)"""
    out = os.path.abspath(out_dir)
    roots = [r for r in (_dir("C3X_STOCK_ART", False), _dir("SCENARIO_STOCK_ART", False)) if r]
    game_art = any(f"{os.sep}Art{os.sep}{d}" in out + os.sep for d in ("DayNight", "Districts"))
    stock = any(out == r or out.startswith(r + os.sep) for r in roots)
    assert not (game_art or stock), f"refusing to write into a game Art folder or the stock art: {out}"
    return out
