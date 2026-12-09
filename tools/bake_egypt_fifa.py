#!/usr/bin/env python3
"""Bake the Egyptian Premier League from FIFA's public v3 API (no key).
Season id is resolved at runtime; competition id 2000000054 is stable.
Writes data/egypt_fifa.js. On any failure it leaves the previous file alone."""
import json, os, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "fifa_cache")
OUT = os.path.join(ROOT, "data", "egypt_fifa.js")
OUT_LU = os.path.join(ROOT, "data", "egypt_lineups.js")
COMP = "2000000054"
API = "https://api.fifa.com/api/v3"
HDR = {"User-Agent": "Mozilla/5.0 (compatible; AquilaStats/1.0)", "Accept": "application/json"}

def get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            r = urllib.request.Request(url, headers=HDR)
            with urllib.request.urlopen(r, timeout=45) as f:
                return json.load(f)
        except Exception as e:  # noqa
            last = e
            time.sleep(1.5 * (i + 1))
    raise last

def txt(v):
    if isinstance(v, list):
        for loc in ("en-gb", "en-GB", "en"):
            for x in v:
                if x.get("Locale") == loc:
                    return x.get("Description") or ""
        return (v[0].get("Description") if v else "") or ""
    return v or ""

def stadium(v):
    if isinstance(v, dict):
        return txt(v.get("Name")) or txt(v.get("Description"))
    return txt(v)

def cached_live(mid):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, mid + ".json")
    if os.path.exists(p):
        try:
            return json.load(open(p))
        except Exception:
            pass
    d = get(f"{API}/live/football/{mid}?language=en")
    json.dump(d, open(p, "w"), ensure_ascii=False)
    return d

def side(t):
    players = []
    for p in (t.get("Players") or []):
        players.append({
            "id": p.get("IdPlayer"),
            "n": txt(p.get("PlayerName")) or txt(p.get("ShortName")),
            "num": p.get("ShirtNumber"),
            "pos": p.get("Position"),
            "st": p.get("Status"),          # 1 starter, 2 substitute
            "cap": bool(p.get("Captain")),
        })
    return {
        "name": txt(t.get("TeamName")),
        "coach": (txt((t.get("Coaches") or [{}])[0].get("Name")) if t.get("Coaches") else ""),
        "tactics": t.get("Tactics") or "",
        "players": players,
        "goals": [{"p": g.get("IdPlayer"), "min": g.get("Minute"), "type": g.get("Type")} for g in (t.get("Goals") or [])],
        "cards": [{"p": c.get("IdPlayer"), "min": c.get("Minute"), "type": c.get("Card")} for c in (t.get("Bookings") or [])],
        "subs": [{"off": s.get("IdPlayerOff"), "on": s.get("IdPlayerOn"), "min": s.get("Minute")} for s in (t.get("Substitutions") or [])],
    }

def main():
    seasons = get(f"{API}/seasons?idCompetition={COMP}")
    rows = seasons.get("Results") or []
    if not rows:
        sys.exit("no seasons")
    season = rows[0]
    sid = season["IdSeason"]
    cal_en = get(f"{API}/calendar/matches?idCompetition={COMP}&idSeason={sid}&count=500&language=en")
    cal_ar = get(f"{API}/calendar/matches?idCompetition={COMP}&idSeason={sid}&count=500&language=ar")
    ar_team = {}
    for m in cal_ar.get("Results") or []:
        for k in ("Home", "Away"):
            t = m.get(k) or {}
            if t.get("IdTeam"):
                ar_team[t["IdTeam"]] = txt(t.get("TeamName"))
    teams, matches = {}, []
    for m in cal_en.get("Results") or []:
        h, a = m.get("Home") or {}, m.get("Away") or {}
        for t in (h, a):
            tid = t.get("IdTeam")
            if tid and tid not in teams:
                teams[tid] = {"n": txt(t.get("TeamName")), "ar": ar_team.get(tid, ""), "ab": t.get("Abbreviation") or ""}
        matches.append({
            "id": m.get("IdMatch"), "d": m.get("Date"), "md": m.get("MatchDay"),
            "st": m.get("MatchStatus"), "h": h.get("IdTeam"), "a": a.get("IdTeam"),
            "hs": h.get("Score"), "as": a.get("Score"),
            "stad": stadium(m.get("Stadium")), "win": m.get("Winner"),
        })
    matches.sort(key=lambda x: (x["d"] or ""))
    lineups = {}
    done = [m for m in matches if m["st"] == 0]
    for i, m in enumerate(done):
        try:
            d = cached_live(m["id"])
        except Exception as e:
            print("skip lineup", m["id"], e)
            continue
        bp = d.get("BallPossession") or {}
        lineups[m["id"]] = {
            "h": side(d.get("HomeTeam") or {}), "a": side(d.get("AwayTeam") or {}),
            "pos": [bp.get("OverallHome"), bp.get("OverallAway")],
            "att": d.get("Attendance"), "stad": stadium(d.get("Stadium")),
        }
    out = {
        "src": "FIFA", "comp": COMP, "seasonId": sid,
        "season": txt(season.get("Name")).replace("Premier League ", ""),
        "baked": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "teams": teams, "matches": matches, "lineups": lineups,
    }
    lu = out.pop("lineups")
    js = "/* Egyptian Premier League, baked from api.fifa.com v3 (no key). Do not edit by hand. */\nwindow.AQ_EGY_FIFA=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n"
    tmp = OUT + ".tmp"
    open(tmp, "w").write(js)
    os.replace(tmp, OUT)
    jl = "/* Egyptian Premier League line-ups, baked from api.fifa.com v3. Do not edit by hand. */\nwindow.AQ_EGY_LU=" + json.dumps(lu, ensure_ascii=False, separators=(",", ":")) + ";\n"
    tmp = OUT_LU + ".tmp"
    open(tmp, "w").write(jl)
    os.replace(tmp, OUT_LU)
    print("season", out["season"], sid, "| matches", len(matches), "| finished", len(done), "| lineups", len(lineups), "| teams", len(teams), "|", len(js) // 1024, "KB +", len(jl) // 1024, "KB lineups")

if __name__ == "__main__":
    main()
