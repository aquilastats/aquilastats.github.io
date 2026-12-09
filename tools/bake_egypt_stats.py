#!/usr/bin/env python3
"""Season totals for the Egyptian Premier League, aggregated from the FIFA match
sheets already cached by bake_egypt_fifa.py. No extra network calls.
Writes data/egypt_stats.js. Minutes are derived: 90 per match, minus the minute a
player went off or plus the minute he came on. Stoppage time is not counted."""
import json, os, re, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "fifa_cache")
SRC = os.path.join(ROOT, "data", "egypt_fifa.js")
OUT = os.path.join(ROOT, "data", "egypt_stats.js")

def mins(s):
    m = re.match(r"(\d+)", str(s or ""))
    return int(m.group(1)) if m else None

def txt(v):
    if isinstance(v, list):
        for loc in ("en-gb", "en-GB", "en"):
            for x in v:
                if x.get("Locale") == loc:
                    return x.get("Description") or ""
        return (v[0].get("Description") if v else "") or ""
    return v or ""

def main():
    base = json.loads(open(SRC).read().split("window.AQ_EGY_FIFA=", 1)[1].rstrip().rstrip(";"))
    teams = base["teams"]
    played = [m for m in base["matches"] if m["st"] == 0]
    agg = {}
    sheets = 0
    for m in played:
        p = os.path.join(CACHE, m["id"] + ".json")
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        sheets += 1
        for key, tid in (("HomeTeam", m["h"]), ("AwayTeam", m["a"])):
            t = d.get(key) or {}
            off, on = {}, {}
            for s in (t.get("Substitutions") or []):
                mi = mins(s.get("Minute"))
                if mi is None:
                    continue
                if s.get("IdPlayerOff"):
                    off[s["IdPlayerOff"]] = mi
                if s.get("IdPlayerOn"):
                    on[s["IdPlayerOn"]] = mi
            red = {}
            for b in (t.get("Bookings") or []):
                if b.get("Card") == 2 and b.get("IdPlayer"):
                    mi = mins(b.get("Minute"))
                    if mi is not None:
                        red[b["IdPlayer"]] = min(red.get(b["IdPlayer"], 999), mi)
            goals = {}
            for g in (t.get("Goals") or []):
                if g.get("IdPlayer"):
                    goals[g["IdPlayer"]] = goals.get(g["IdPlayer"], 0) + 1
            yellows = {}
            for b in (t.get("Bookings") or []):
                if b.get("Card") == 1 and b.get("IdPlayer"):
                    yellows[b["IdPlayer"]] = yellows.get(b["IdPlayer"], 0) + 1
            for pl in (t.get("Players") or []):
                pid = pl.get("IdPlayer")
                if not pid:
                    continue
                a = agg.setdefault(pid, {"id": pid, "n": "", "club": tid, "num": pl.get("ShirtNumber"),
                                         "pos": pl.get("Position"), "ap": 0, "st": 0, "min": 0,
                                         "g": 0, "y": 0, "r": 0})
                a["n"] = a["n"] or txt(pl.get("PlayerName"))
                if pl.get("ShirtNumber") is not None:
                    a["num"] = pl.get("ShirtNumber")
                if pl.get("Status") == 1:
                    a["st"] += 1
                    end = off.get(pid, 90)
                else:
                    if pid not in on:
                        continue          # unused substitute: no appearance
                    end = 90
                a["ap"] += 1
                if pid in red:
                    end = min(end, red[pid])
                a["min"] += max(0, end - (0 if pl.get("Status") == 1 else on.get(pid, 0)))
                a["g"] += goals.get(pid, 0)
                a["y"] += yellows.get(pid, 0)
                if pid in red:
                    a["r"] += 1
    players = list(agg.values())
    for a in players:
        t = teams.get(a["club"]) or {}
        a["cn"] = t.get("n", "")
        a["car"] = t.get("ar", "")
    players.sort(key=lambda x: (-x["g"], -x["min"], x["n"]))
    leaders = {
        "goals": [p["id"] for p in sorted(players, key=lambda x: (-x["g"], -x["min"], x["n"]))[:20]],
        "apps": [p["id"] for p in sorted(players, key=lambda x: (-x["ap"], -x["min"], x["n"]))[:20]],
        "minutes": [p["id"] for p in sorted(players, key=lambda x: (-x["min"], -x["ap"], x["n"]))[:20]],
    }
    # Standings computed from the same results, not copied from anywhere.
    tab = {}
    for m in played:
        if m["hs"] is None or m["as"] is None:
            continue
        for tid in (m["h"], m["a"]):
            t = teams.get(tid) or {}
            tab.setdefault(tid, {"id": tid, "n": t.get("n", ""), "ar": t.get("ar", ""),
                                 "p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "pts": 0})
        h, a = tab[m["h"]], tab[m["a"]]
        h["p"] += 1; a["p"] += 1
        h["gf"] += m["hs"]; h["ga"] += m["as"]
        a["gf"] += m["as"]; a["ga"] += m["hs"]
        if m["hs"] > m["as"]:
            h["w"] += 1; a["l"] += 1; h["pts"] += 3
        elif m["hs"] < m["as"]:
            a["w"] += 1; h["l"] += 1; a["pts"] += 3
        else:
            h["d"] += 1; a["d"] += 1; h["pts"] += 1; a["pts"] += 1
    table = sorted(tab.values(), key=lambda r: (-r["pts"], -(r["gf"] - r["ga"]), -r["gf"], r["n"]))
    for i, r in enumerate(table, 1):
        r["r"] = i; r["gd"] = r["gf"] - r["ga"]

    if sheets == 0:
        print("no cached match sheets; leaving the previous stats file alone")
        raise SystemExit(1)
    out = {"src": "FIFA", "season": base["season"], "baked": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "sheets": sheets, "players": players, "leaders": leaders, "table": table}
    js = "/* Egyptian Premier League season totals, aggregated from FIFA match sheets. Do not edit by hand. */\nwindow.AQ_EGY_STATS=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n"
    tmp = OUT + ".tmp"
    open(tmp, "w").write(js)
    os.replace(tmp, OUT)
    print("table", len(table), "rows, leader", table[0]["n"] if table else "-")
    print("sheets", sheets, "| players", len(players), "| top:", [(p["n"], p["g"], p["ap"], p["min"]) for p in players[:5]], "|", len(js) // 1024, "KB")

if __name__ == "__main__":
    main()
