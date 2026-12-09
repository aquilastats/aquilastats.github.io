#!/usr/bin/env python3
"""Write data/excluded.js: the clubs and players the owner's instruction keeps off
the site, resolved from the baked data rather than typed by hand.

Competitions are excluded by country in tools/discover_leagues.py. Clubs are
identified by the country code the feed puts in its own team slug, stored as
"cy" by the bake. Players are identified by the nationality the feed carries
("nat"), which it has for about four in five squad players; where the feed has
no nationality there is nothing to check against.

This file exists so every page knows the list even when it never loads the
competition file the club appears in. It carries ids only: publishing the names
here would defeat the point, and the repository is public. Re-run after any bake.

The names are never committed. They are resolved at bake time from the source
feed: first from the freshly baked squads, then, for an id the current bake did
not see, from the feed's athlete record for that id. The local
tools/excluded_names.json is written for the bake tools that need it in the same
run and is git-ignored, so the names never enter the repository.
"""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXCLUDED_COUNTRIES = {"Israel"}          # owner instruction, see discover_leagues.py
EXCLUDED_NATIONALITIES = {"Israel"}      # owner instruction

clubs, players, names = {}, {}, set()
# Seed from the last run: once the nationality and the name are stripped from the
# data, they cannot be re-discovered from it, so the ids carry forward.
_prev_ids = os.path.join(os.path.dirname(os.path.abspath(__file__)), "excluded_ids.json")
try:
    _prev = json.load(open(_prev_ids, encoding="utf-8"))
    for _id in _prev.get("clubs") or []:
        clubs[str(_id)] = 1
    for _id in _prev.get("players") or []:
        players[str(_id)] = 1
except Exception:
    pass
def feed_name(pid):
    """The feed's own record for one athlete id. Used to recover the name of an id
    carried forward from an earlier bake without ever storing the name in the repo."""
    import urllib.request
    url = "https://sports.core.api.espn.com/v2/sports/soccer/leagues/eng.1/athletes/%s" % pid
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            d = json.load(r)
        return (d.get("displayName") or d.get("fullName") or "").strip()
    except Exception:
        return ""


# Names are never read from a committed file: the repository carries ids only, and
# a committed list of the very names the owner asked us to withhold would defeat
# the instruction the moment the repository is public. A local, git-ignored seed
# is used when it exists so two runs in a row still agree; the feed below is the
# real source, and every id carried forward is resolved to its name from the
# freshly baked squads before those names are stripped.
_prev_names = os.path.join(os.path.dirname(os.path.abspath(__file__)), "excluded_names.json")
try:
    names.update(json.load(open(_prev_names, encoding="utf-8")).get("names") or [])
except Exception:
    pass
for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.js"))):
    base = os.path.basename(path)
    if base in ("index.js", "today.js"):
        continue
    raw = open(path, encoding="utf-8").read()
    if base.endswith(".sq.js"):
        m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
        if not m:
            continue
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        for team in d.values():
            for p in team.get("players") or []:
                if not p.get("id"):
                    continue
                pid = str(p["id"])
                if p.get("nat") in EXCLUDED_NATIONALITIES:
                    players[pid] = 1
                if pid in players and p.get("n"):
                    # an id carried forward from an earlier run gets its name back
                    # from the feed here, so the name never has to be committed
                    names.add(p["n"].strip())
        continue
    if base.endswith(".md.js"):
        continue
    m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
    if not m:
        continue
    try:
        d = json.loads(m.group(1))
    except ValueError:
        continue
    for tid, t in (d.get("teams") or {}).items():
        if (t or {}).get("cy") in EXCLUDED_COUNTRIES:
            clubs[str(tid)] = 1

# Every excluded id must have a name, or the name-keyed masks below cannot run.
# Recover any the current bake did not see from the feed itself.
_named_ids = set()
for _path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.sq.js"))):
    _raw = open(_path, encoding="utf-8").read()
    _m = re.search(r"=\s*(\{.*\});\s*$", _raw, re.S)
    if not _m:
        continue
    try:
        _d = json.loads(_m.group(1))
    except ValueError:
        continue
    for _team in _d.values():
        for _p in _team.get("players") or []:
            if str(_p.get("id")) in players and _p.get("n"):
                _named_ids.add(str(_p["id"]))
for _pid in sorted(players):
    if _pid in _named_ids:
        continue
    _nm = feed_name(_pid)
    if _nm:
        names.add(_nm)

out = ("/* Generated by tools/build_exclusions.py from the baked data. Do not edit.\n"
       "   Owner instruction: these clubs and players are not named or shown on the site.\n"
       "   Their rows and every number in them stay. */\n"
       "window.AQ_EXCLUDED_DATA=%s;\n"
       % json.dumps({"clubs": clubs, "players": players}, ensure_ascii=False, sort_keys=True))
dest = os.path.join(ROOT, "data", "excluded.js")
old = open(dest, encoding="utf-8").read() if os.path.exists(dest) else ""
if old != out:
    open(dest, "w", encoding="utf-8").write(out)
# Ids for the bake tools, which strip what must not be shown at the data layer
# rather than leaving it for a component to remember.
ids_local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "excluded_ids.json")
ids_out = json.dumps({"clubs": sorted(clubs), "players": sorted(players)})
if (open(ids_local, encoding="utf-8").read() if os.path.exists(ids_local) else "") != ids_out:
    open(ids_local, "w", encoding="utf-8").write(ids_out)

# The feed caches are committed too, so they must not carry the names either.
# A cache entry is rebuilt from the feed on the next run, so stripping the name
# costs nothing; the id, the shirt number and every stat stay.
_sq_cache = os.path.join(os.path.dirname(os.path.abspath(__file__)), "squad_cache.json")
try:
    _c = json.load(open(_sq_cache, encoding="utf-8"))
except Exception:
    _c = None
if _c:
    _ch = False
    for _tid, _ent in _c.items():
        for _p in ((_ent or {}).get("squad") or {}).get("players") or []:
            if str(_p.get("id")) in players and (_p.get("n") or _p.get("ar")):
                _p.pop("n", None)
                _p.pop("ar", None)
                _p["x"] = 1
                _ch = True
    if _ch:
        open(_sq_cache, "w", encoding="utf-8").write(json.dumps(_c, ensure_ascii=False))
        print("squad_cache: stripped withheld names")

_ph_cache = os.path.join(os.path.dirname(os.path.abspath(__file__)), "photos_cache.json")
try:
    _pc = json.load(open(_ph_cache, encoding="utf-8"))
except Exception:
    _pc = None
if _pc:
    _drop = [k for k in _pc if k.strip() in names]
    for k in _drop:
        _pc.pop(k, None)
    if _drop:
        open(_ph_cache, "w", encoding="utf-8").write(json.dumps(_pc, ensure_ascii=False))
        print("photos_cache: dropped %d withheld entries" % len(_drop))

local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "excluded_names.json")
out_names = json.dumps({"names": sorted(names)}, ensure_ascii=False)
if (open(local, encoding="utf-8").read() if os.path.exists(local) else "") != out_names:
    open(local, "w", encoding="utf-8").write(out_names)
# Owner instruction, applied where the data is built: an excluded player's
# nationality is removed from the squad data itself, so no page can show it by
# forgetting a check. The row, the shirt number and every stat stay.
stripped = 0
for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.sq.js"))):
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"(window\.AQ_SQUADS=window\.AQ_SQUADS\|\|\{\};AQ_SQUADS\[[^\]]+\]=)(\{.*\});\s*$", raw, re.S)
    if not m:
        continue
    try:
        d = json.loads(m.group(2))
    except ValueError:
        continue
    changed = False
    for team in d.values():
        for p in team.get("players") or []:
            if str(p.get("id")) in players:
                for f in ("nat", "n", "ar"):
                    if p.pop(f, None) is not None:
                        changed = True
                        stripped += 1
                if p.get("x") != 1:
                    p["x"] = 1
                    changed = True
    if changed:
        out_sq = m.group(1) + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n"
        open(path, "w", encoding="utf-8").write(out_sq)

masked_md = 0
for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.md.js"))):
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"(window\.AQ_MD=window\.AQ_MD\|\|\{\};AQ_MD\[[^\]]+\]=)(\{.*\});\s*$", raw, re.S)
    if not m:
        continue
    try:
        d = json.loads(m.group(2))
    except ValueError:
        continue
    changed = False
    for match in d.values():
        for side in match.get("sides") or []:
            for p in side.get("xi") or []:
                if str(p.get("id")) in players and (p.get("n") or p.get("ar")):
                    p["n"] = ""
                    p.pop("ar", None)
                    p["x"] = 1
                    changed = True
                    masked_md += 1
        for key in ("goals", "cards"):
            for ev in match.get(key) or []:
                for fld in ("n", "a"):
                    v = ev.get(fld)
                    if v and v.strip() in names:
                        ev[fld] = ""
                        ev["x" if fld == "n" else "xa"] = 1
                        changed = True
                        masked_md += 1
    if changed:
        open(path, "w", encoding="utf-8").write(m.group(1) + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")


# Names can also reach the page outside the squad and match files: the Fantasy
# Premier League pool that team.html and player.html read, the scorer and assist
# lists on the league pages, and the header search index built from them. The
# same instruction applies there, so they are masked the same way: the row and
# every number stay, the name goes, and the page shows "Unknown player".
masked_other = 0

def _mask_lists(path, keys=("n", "ar")):
    global masked_other
    raw = open(path, encoding="utf-8").read()
    m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
    if not m:
        return
    try:
        d = json.loads(m.group(1))
    except ValueError:
        return
    changed = False
    for key in keys:
        for row in d.get(key) or []:
            if (row.get("n") or "").strip() in names or (row.get("ar") or "").strip() in names:
                row["n"] = ""
                row.pop("ar", None)
                row["x"] = 1
                changed = True
                masked_other += 1
    if changed:
        open(path, "w", encoding="utf-8").write(
            raw[:m.start(1)] + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + raw[m.end(1):])

# The FPL pool: same treatment, keyed by the full name the feed carries.
_fpl = os.path.join(ROOT, "data", "data.js")
if os.path.exists(_fpl):
    raw = open(_fpl, encoding="utf-8").read()
    m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
    if m:
        try:
            d = json.loads(m.group(1))
        except ValueError:
            d = None
        if d is not None:
            changed = False
            for pl in d.get("players") or []:
                if (pl.get("fn") or "").strip() in names or (pl.get("n") or "").strip() in names:
                    pl["n"] = ""
                    pl["fn"] = ""
                    pl["x"] = 1
                    changed = True
                    masked_other += 1
            if changed:
                open(_fpl, "w", encoding="utf-8").write(
                    raw[:m.start(1)] + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + raw[m.end(1):])

# Every competition's scorer and assist list.
for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.js"))):
    base = os.path.basename(path)
    if base in ("index.js", "today.js") or base.endswith((".sq.js", ".md.js")):
        continue
    _mask_lists(path, ("scorers", "assists"))

# The search index is rebuilt from those lists; drop the rows whose name is gone.
_se = os.path.join(ROOT, "data", "search_extra.js")
if os.path.exists(_se):
    raw = open(_se, encoding="utf-8").read()
    m = re.search(r"=\s*(\[.*\]);\s*$", raw, re.S)
    if m:
        try:
            arr = json.loads(m.group(1))
        except ValueError:
            arr = None
        if arr is not None:
            keep = [x for x in arr if (x.get("n") or "").strip() not in names and (x.get("ar") or "").strip() not in names]
            if len(keep) != len(arr):
                masked_other += len(arr) - len(keep)
                open(_se, "w", encoding="utf-8").write(
                    raw[:m.start(1)] + json.dumps(keep, ensure_ascii=False, separators=(",", ":")) + raw[m.end(1):])

print("excluded: %d clubs, %d players; %d fields stripped from squad rows"
      % (len(clubs), len(players), stripped) + "; %d match-detail names masked; %d rows masked in the pool, scorer lists and search" % (masked_md, masked_other))
