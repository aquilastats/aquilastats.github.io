#!/usr/bin/env python3
"""Search index for the pages the header search did not know about: the seven
competitions, the Egyptian league page, and Egyptian league players."""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "search_extra.js")

def load(path, var=None):
    raw = open(path, encoding="utf-8").read()
    m = re.search(r"=\s*(\{.*\}|\[.*\]);\s*$", raw, re.S)
    return json.loads(m.group(1))

def main():
    out = []
    idx = load(os.path.join(ROOT, "data", "leagues", "index.js"))
    for l in idx:
        out.append({"n": l.get("name", ""), "ar": l.get("ar", ""), "u": "leagues.html?l=" + l["code"],
                    "k": "c", "sub": l.get("season", "")})
    out.append({"n": "Egyptian Premier League", "ar": "الدوري المصري", "u": "egypt.html", "k": "c", "sub": "2026/2027"})
    stats = os.path.join(ROOT, "data", "egypt_stats.js")
    if os.path.exists(stats):
        d = load(stats, "AQ_EGY_STATS")
        for p in d.get("players") or []:
            if not p.get("n"):
                continue
            g = p.get("g")
            out.append({"n": p["n"], "ar": "", "u": "egypt.html?p=" + str(p["id"]), "k": "p",
                        "sub": (p.get("cn") or p.get("car") or "") + (" · " + str(g) + " goals" if g else ""),
                        "subAr": (p.get("car") or p.get("cn") or "") + (" · " + str(g) + " هدف" if g else ""),
                        "tm": int(g or 0)})
    # Top scorers and assisters from every competition the site carries, so the
    # search knows the players who are visible on the league pages.
    ldir = os.path.join(ROOT, "data", "leagues")
    seen = set()
    try:
        fpl = load(os.path.join(ROOT, "data", "data.js"))
        for pl in fpl.get("players") or []:
            for nm in (pl.get("n") or "", pl.get("fn") or ""):
                if nm:
                    seen.add(nm.strip().lower())
    except Exception:
        pass
    for f in sorted(os.listdir(ldir)):
        if not f.endswith(".js") or f.endswith(".md.js") or f in ("index.js", "today.js"):
            continue
        code = f[:-3]
        try:
            d = load(os.path.join(ldir, f))
        except Exception:
            continue
        for key, lim, word, word_ar in (("scorers", 12, "goals", "هدف"), ("assists", 6, "assists", "صناعة")):
            for row in (d.get(key) or [])[:lim]:
                n = (row.get("n") or "").strip()
                if not n:
                    continue
                k = n.lower()
                if k in seen:
                    continue
                seen.add(k)
                team = row.get("tn") or ""
                v = row.get("v")
                tail = (" · " + str(v) + " " + word) if v else ""
                tail_ar = (" · " + str(v) + " " + word_ar) if v else ""
                out.append({"n": n, "ar": "", "u": "leagues.html?l=" + code + "&tab=scorers", "k": "p",
                            "sub": team + tail, "subAr": team + tail_ar, "tm": int(v or 0)})
    js = "/* Extra search entries: competitions and Egyptian league players. Do not edit by hand. */\nwindow.AQ_EXTRA=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n"
    open(OUT, "w").write(js)
    print("search_extra:", len(out), "entries,", len(js) // 1024, "KB")

if __name__ == "__main__":
    main()
