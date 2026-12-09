#!/usr/bin/env python3
"""Bake squads and match details for the six ESPN competitions.

  python3 tools/bake_extras.py --what=squads   # one roster per club, cached a week
  python3 tools/bake_extras.py --what=matches  # lineups and stats for fixtures in the window
  python3 tools/bake_extras.py --what=all --only=ita.1

Writes data/leagues/<code>.sq.js and data/leagues/<code>.md.js. Nothing is invented:
fields ESPN does not return are left out and the pages say so.
"""
import argparse, datetime, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_leagues as B

ROOT = B.ROOT
OUT = B.OUT
CACHE = os.path.join(ROOT, "tools", "squad_cache.json")
WINDOW_DAYS = 7
POS = {"G": "GK", "D": "DF", "M": "MF", "F": "FW", "GK": "GK", "DF": "DF", "MF": "MF", "FW": "FW"}


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def load_js(path):
    if not os.path.exists(path):
        return None
    try:
        return json.loads(re.search(r"=\s*(\{.*\})\s*;?\s*$", open(path).read(), re.S).group(1))
    except Exception:
        return None


def load(path, default):
    if os.path.exists(path):
        try:
            return json.load(open(path))
        except Exception:
            return default
    return default


def save(path, obj):
    tmp = path + ".tmp"
    json.dump(obj, open(tmp, "w"), ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def pos_of(p):
    a = (p.get("athlete") or p)
    return POS.get(((a.get("position") or {}).get("abbreviation") or ""), ((a.get("position") or {}).get("abbreviation") or ""))


# A resolved Arabic title that is really a Wikipedia disambiguation page is not a
# name: reject it and keep the feed's Latin name. Reported on write, never shipped.
AR_BAD = ("توضيح", "(disambiguation)")


def ar_ok(v):
    return bool(v) and not any(m in v for m in AR_BAD)


def player_of(p, ar):
    a = p.get("athlete") or p
    name = a.get("displayName") or a.get("fullName") or ""
    if not name:
        return None
    out = {"id": str(a.get("id")), "n": name}
    an = ar(name)
    if an and not ar_ok(an):
        print("  disambiguation title rejected:", an)
        an = None
    if an:
        out["ar"] = an
    j = p.get("jersey") or a.get("jersey")
    if j:
        out["num"] = str(j)
    po = pos_of(p)
    if po:
        out["pos"] = po
    age = a.get("age")
    if age:
        out["age"] = age
    nat = ((a.get("citizenship") or "") or ((a.get("birthPlace") or {}).get("country")) or "")
    if nat:
        out["nat"] = nat
    return out


def squads(cfgs, ar, budget=None):
    """A fixed slice of cold rosters per run: the cache is stamped when a squad is
    fetched, so the next run naturally picks up the oldest ones and every run
    still deploys."""
    budget = [300 if budget is None else budget]
    skipped = 0
    cache = load(CACHE, {})
    today = now().date().isoformat()
    for cfg in cfgs:
        code = cfg["code"]
        lg = load_js(os.path.join(OUT, code + ".js"))
        if not lg:
            print("skip (no league file)", code); continue
        data = load_js(os.path.join(OUT, code + ".sq.js")) or {}
        teams = list(lg["teams"].keys())
        for i, tid in enumerate(teams):
            ent = cache.get(tid)
            if ent and ent.get("at", "")[:10] > (now() - datetime.timedelta(days=7)).date().isoformat():
                data[tid] = ent["squad"]
                continue
            if budget[0] <= 0:
                skipped += 1
                continue
            budget[0] -= 1
            try:
                r = B.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/teams/{tid}/roster")
            except Exception as e:
                print("roster fail", code, tid, e); continue
            players = []
            for grp in r.get("athletes", []):
                items = grp.get("items") if isinstance(grp, dict) else None
                for p in (items or []):
                    pl = player_of(p, ar)
                    if pl:
                        if not pl.get("pos") and isinstance(grp, dict):
                            pl["pos"] = POS.get(grp.get("position") or "", "")
                        players.append(pl)
            if not players:
                for p in r.get("athletes", []):
                    if isinstance(p, dict) and p.get("displayName"):
                        pl = player_of(p, ar)
                        if pl:
                            players.append(pl)
            squad = {"players": players}
            data[tid] = squad
            cache[tid] = {"at": now().isoformat(timespec="seconds"), "squad": squad}
            if i % 10 == 0:
                save(CACHE, cache)
        save(CACHE, cache)
        # Owner instruction at the data layer: an excluded player's nationality is
        # never written, so no page can leak it by forgetting a check.
        for _team in data.values():
            for _p in _team.get("players") or []:
                if str(_p.get("id")) in EXCLUDED_IDS:
                    for _f in ("nat", "n", "ar"):
                        _p.pop(_f, None)
                    _p["x"] = 1
        if not data:
            # Nothing fetched and nothing cached: leave the file alone rather than
            # publishing an empty squad list for the competition.
            print(f"squads {code}: nothing to write")
            continue
        js = "window.AQ_SQUADS=window.AQ_SQUADS||{};AQ_SQUADS[%s]=%s;\n" % (json.dumps(code), json.dumps(data, ensure_ascii=False, separators=(",", ":")))
        B.write_if_changed(os.path.join(OUT, code + ".sq.js"), js)
        n = sum(len(v["players"]) for v in data.values())
        print(f"squads {code}: {len(data)} teams, {n} players")
        if budget[0] <= 0 and skipped:
            print(f"roster slice used up; {skipped} cold rosters left for the next run")


def details(cfgs, ar, refresh=False):
    lo = now() - datetime.timedelta(days=WINDOW_DAYS)
    hi = now() + datetime.timedelta(days=WINDOW_DAYS)
    for cfg in cfgs:
        code = cfg["code"]
        lg = load_js(os.path.join(OUT, code + ".js"))
        if not lg:
            continue
        path = os.path.join(OUT, code + ".md.js")
        data = load_js(path) or {}
        todo = []
        for f in lg["fixtures"]:
            try:
                d = datetime.datetime.strptime(f["d"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
            except Exception:
                continue
            if lo <= d <= hi:
                todo.append(f)
        for f in todo:
            eid = str(f["id"])
            # refresh entries written before the timeline carried cards and assists
            if eid in data and "cards" in data[eid] and not refresh:
                continue
            try:
                sm = B.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/summary?event={eid}")
            except Exception as e:
                print("summary fail", code, eid, e); continue
            gi = sm.get("gameInfo") or {}
            venue = ((gi.get("venue") or {}).get("fullName")) or f.get("v") or ""
            att = gi.get("attendance")
            sides = []
            for r in (sm.get("rosters") or []):
                team = r.get("team") or {}
                xi = []
                for p in (r.get("roster") or []):
                    pl = player_of(p, ar)
                    if not pl:
                        continue
                    pl["st"] = 1 if p.get("starter") else 0
                    stats = p.get("stats") or []
                    if stats:
                        sm_ = {s.get("name"): s.get("displayValue") for s in stats if s.get("name")}
                        if sm_:
                            pl["s"] = {k: v for k, v in sm_.items() if k in ("goals","assists","shotsSummary","rating","appearances","foulsCommitted","yellowCards","redCards","saves","possessionPct","totalPasses")}
                    xi.append(pl)
                sides.append({"t": str(team.get("id")), "n": team.get("displayName") or "", "formation": r.get("formation") or "", "xi": xi})
            goals = []
            cards = []
            for k in (sm.get("keyEvents") or []):
                kind = ((k.get("type") or {}).get("text") or "").lower()
                clock = k.get("clock", {}).get("displayValue") or ""
                parts = k.get("participants") or []
                who = ((parts[0].get("athlete") or {}).get("displayName") if parts else "") or ""
                t = (k.get("team") or {}).get("id")
                tid = str(t) if t else ""
                if k.get("scoringPlay") or "goal" in kind:
                    assist = ((parts[1].get("athlete") or {}).get("displayName") if len(parts) > 1 else "") or ""
                    desc = (k.get("text") or "").lower()
                    q = ""
                    if k.get("ownGoal") or "own goal" in desc:
                        q = "own goal"
                    else:
                        for key, label in (("header", "header"), ("free kick", "free kick"), ("penalty", "penalty"),
                                           ("right footed", "right foot"), ("left footed", "left foot")):
                            if key in desc:
                                q = label
                                break
                    mn, ma = mask_name(who), mask_name(assist)
                    g = {"m": clock, "t": tid, "n": mn, "own": bool(k.get("ownGoal")), "a": ma, "q": q}
                    if mn != (who or ""):
                        g["x"] = 1
                    if ma != (assist or ""):
                        g["xa"] = 1
                    goals.append(g)
                elif "card" in kind:
                    mn = mask_name(who)
                    c = {"m": clock, "t": tid, "n": mn, "c": "y" if "yellow" in kind else "r"}
                    if mn != (who or ""):
                        c["x"] = 1
                    cards.append(c)
            stats = {}
            for bt in ((sm.get("boxscore") or {}).get("teams") or []):
                st = {}
                for s in (bt.get("statistics") or []):
                    st[s.get("name")] = s.get("displayValue")
                stats[str((bt.get("team") or {}).get("id"))] = st
            data[eid] = {"v": venue, "att": att, "sides": sides, "goals": goals, "cards": cards, "stats": stats}
        js = "window.AQ_MD=window.AQ_MD||{};AQ_MD[%s]=%s;\n" % (json.dumps(code), json.dumps(data, ensure_ascii=False, separators=(",", ":")))
        B.write_if_changed(path, js)
        print(f"details {code}: {len(data)} matches")


EXCL_NAMES = set()
_excl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "excluded_names.json")
try:
    EXCL_NAMES = set(json.load(open(_excl_path, encoding="utf-8")).get("names") or [])
except Exception:
    pass


EXCLUDED_IDS = set()
try:
    EXCLUDED_IDS = set(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                   "excluded_ids.json"), encoding="utf-8")).get("players") or [])
except Exception:
    pass


def mask_name(nm):
    """Owner instruction: an excluded player is never named. The feed gives a
    scorer's name with no id, so the mask happens here, at bake time."""
    if nm and nm.strip() in EXCL_NAMES:
        return ""
    return nm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", choices=["squads", "matches", "all"], default="all")
    ap.add_argument("--only", default="")
    ap.add_argument("--refresh", action="store_true", help="re-fetch match details even when they are already stored")
    ap.add_argument("--rosters", type=int, default=300, help="most cold rosters to fetch in one run")
    a = ap.parse_args()
    cfgs = [c for c in B.LEAGUES if not a.only or c["code"] in a.only.split(",")]
    ar = B.ar_for
    if a.what in ("squads", "all"):
        squads(cfgs, ar, a.rosters)
    if a.what in ("matches", "all"):
        details(cfgs, ar, a.refresh)


if __name__ == "__main__":
    main()
