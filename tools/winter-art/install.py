"""Install the winter city and district art from Art-dev/ into a C3X mod folder.
(Cities come from Art-dev/VanillaTerrain/Winter, districts from Art-dev/Districts/Winter.)

usage: install.py <C3X folder> [check|install|restore] [--force]

  <C3X folder>  the C3X mod folder inside Conquests, e.g. .../Conquests/C3X_R29
  check         (default) say what install would do; changes nothing
  install       back up the files it replaces, then copy the winter art in
  restore       put the backed-up files back

stock_r28.md5 lists every file in the set: its path under Art/ and the md5 of the stock C3X R28
version. For each one, the game file of the same name (any case; the game's spelling is kept):
  * is replaced      when it is still the stock R28 version
  * is left alone    when it already matches Art-dev
  * is skipped       when it is neither: a newer C3X release (or someone) changed it, so the
                     winter version may be out of date. --force replaces those too.
  * is reported      when the release doesn't have it at all
Backups go to work/backup/<C3X folder name>/<path under Art/> ($WINTER_WORK moves work/); an
existing backup is never overwritten. Needs only the Python standard library.
"""
import os, sys, shutil, hashlib
from paths import art_dev, HERE, WORK

MANIFEST = os.path.join(HERE, "stock_r28.md5")


def md5(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def resolve(root, rel):
    """root/rel matched one path component at a time, ignoring case; None if missing."""
    cur = root
    for part in rel.split("/"):
        try:
            names = {n.lower(): n for n in os.listdir(cur)}
        except (FileNotFoundError, NotADirectoryError):
            return None
        if part.lower() not in names:
            return None
        cur = os.path.join(cur, names[part.lower()])
    return cur


def plan(mod, force):
    """[(action, rel, game_path, winter_path)]; action in replace/current/changed/missing."""
    out = []
    for line in open(MANIFEST):
        stock, rel = line.rstrip("\n").split("  ", 1)
        winter = art_dev(rel)
        assert os.path.isfile(winter), f"missing from Art-dev: {rel}"
        game = resolve(mod, f"Art/{rel}")
        if game is None:
            out.append(("missing", rel, None, winter))
            continue
        h = md5(game)
        if h == md5(winter):
            out.append(("current", rel, game, winter))
        elif h == stock or force:
            out.append(("replace", rel, game, winter))
        else:
            out.append(("changed", rel, game, winter))
    return out


def report(P):
    for act in ("replace", "current", "changed", "missing"):
        rels = [rel for a, rel, _, _ in P if a == act]
        print(f"{act:8s} {len(rels):5d}", ("e.g. " + ", ".join(rels[:3])) if rels and act != "replace" else "")
    changed = [rel for a, rel, _, _ in P if a == "changed"]
    if changed:
        print("\n'changed' files differ from stock C3X R28, so this release (or someone) changed them.\n"
              "They were left alone. Compare them before using --force:")
        for rel in changed[:50]:
            print("   ", rel)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--force"]
    force = "--force" in sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    mod = os.path.abspath(args[0])
    cmd = args[1] if len(args) > 1 else "check"
    if not os.path.isdir(os.path.join(mod, "Art")):
        raise SystemExit(f"{mod} has no Art folder; pass the C3X mod folder, e.g. Conquests/C3X_R29")
    backup = os.path.join(WORK, "backup", os.path.basename(mod.rstrip(os.sep)))

    if cmd == "check":
        report(plan(mod, force))
    elif cmd == "install":
        P = plan(mod, force)
        todo = [(rel, game, winter) for a, rel, game, winter in P if a == "replace"]
        for rel, game, _ in todo:
            b = os.path.join(backup, rel)
            if not os.path.exists(b):
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(game, b)
                assert md5(b) == md5(game)
        for rel, game, winter in todo:
            shutil.copyfile(winter, game)
            assert md5(game) == md5(winter), game
        report(P)
        print(f"\ninstalled {len(todo)} files; replaced files backed up in {backup}")
    elif cmd == "restore":
        if not os.path.isdir(backup):
            raise SystemExit(f"no backup at {backup}")
        n = skipped = 0
        for dirpath, _, files in os.walk(backup):
            for f in files:
                b = os.path.join(dirpath, f)
                rel = os.path.relpath(b, backup).replace(os.sep, "/")
                game = resolve(mod, f"Art/{rel}")
                winter = art_dev(rel)
                if game and not force and os.path.isfile(winter) and md5(game) != md5(winter):
                    print("left alone (no longer the winter version):", rel)
                    skipped += 1
                    continue
                shutil.copyfile(b, game or os.path.join(mod, "Art", rel))
                n += 1
        print(f"restored {n} files from {backup}" + (f"; {skipped} left alone (--force restores them)" if skipped else ""))
    else:
        raise SystemExit(__doc__)
