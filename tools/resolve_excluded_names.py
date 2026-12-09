#!/usr/bin/env python3
"""Resolve the withheld players' names from the source feed, at bake time, into a
git-ignored local file.

Why this exists: the name-keyed masks in bake_extras.py and build_exclusions.py
need the names while the bake runs. The repository is public and carries ids
only, because a committed list of the very names the owner asked us to withhold
would defeat the instruction the moment anyone read the repository. So the names
live in tools/excluded_names.json, which is git-ignored, and are rebuilt from
the feed on every bake from the ids in tools/excluded_ids.json.

Run this before bake_extras.py. build_exclusions.py resolves anything new it
discovers itself, so a missing step here only costs a round of lookups.
"""
import json
import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
IDS = os.path.join(HERE, "excluded_ids.json")
LOCAL = os.path.join(HERE, "excluded_names.json")


def feed_name(pid):
    url = "https://sports.core.api.espn.com/v2/sports/soccer/leagues/eng.1/athletes/%s" % pid
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            d = json.load(r)
        return (d.get("displayName") or d.get("fullName") or "").strip()
    except Exception:
        return ""


def main():
    ids = []
    try:
        ids = [str(x) for x in (json.load(open(IDS, encoding="utf-8")).get("players") or [])]
    except Exception:
        ids = []
    names = set()
    try:
        names.update(json.load(open(LOCAL, encoding="utf-8")).get("names") or [])
    except Exception:
        pass
    before = len(names)
    # Re-resolve every id: a name already known is kept, an id with no name is
    # looked up, so a fresh clone with no local file still masks correctly.
    fetched = 0
    for pid in ids:
        nm = feed_name(pid)
        if nm:
            fetched += 1
            names.add(nm)
    out = json.dumps({"names": sorted(names)}, ensure_ascii=False)
    old = open(LOCAL, encoding="utf-8").read() if os.path.exists(LOCAL) else ""
    if old != out:
        open(LOCAL, "w", encoding="utf-8").write(out)
    print("resolve_excluded_names: %d ids, %d resolved from the feed, %d names local (was %d)"
          % (len(ids), fetched, len(names), before))


if __name__ == "__main__":
    main()
