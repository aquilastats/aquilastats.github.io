#!/usr/bin/env python3
"""Rebuild the competition catalog from what ESPN's soccer API actually serves.

Probes every competition the dropdown lists and keeps only those that return a
real standings table AND a real fixture list. Competitions that come back empty
or half-formed are reported and dropped, never added as shells.

Run it, review the counts it prints, and commit tools/leagues_catalog.json.
Hand-written Arabic names already in the catalog are preserved.
"""
import concurrent.futures, datetime, json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(HERE, "leagues_catalog.json")
DROPDOWN = ("https://site.web.api.espn.com/apis/site/v2/leagues/dropdown"
            "?lang=en&region=us&limit=400&sport=soccer")
UA = {"User-Agent": "aquila-catalog"}

# Owner instruction: no Israeli competitions on this site. This is not a data
# judgement and it is not a bug. It is applied by country so a future discovery
# run cannot bring one back through a slug nobody thought of, and it must stay
# here so the exclusion survives every rebuild.
EXCLUDED_COUNTRIES = {"Israel"}

COUNTRY = {
    "eng": "England", "esp": "Spain", "ita": "Italy", "ger": "Germany", "fra": "France",
    "por": "Portugal", "ned": "Netherlands", "bel": "Belgium", "tur": "Turkey", "gre": "Greece",
    "rus": "Russia", "ukr": "Ukraine", "sco": "Scotland", "wal": "Wales", "irl": "Ireland",
    "sui": "Switzerland", "aut": "Austria", "den": "Denmark", "swe": "Sweden", "nor": "Norway",
    "fin": "Finland", "pol": "Poland", "cze": "Czechia", "svk": "Slovakia", "hun": "Hungary",
    "rou": "Romania", "bul": "Bulgaria", "srb": "Serbia", "cro": "Croatia", "slo": "Slovenia",
    "bih": "Bosnia", "alb": "Albania", "mex": "Mexico", "usa": "United States", "bra": "Brazil",
    "arg": "Argentina", "chi": "Chile", "col": "Colombia", "uru": "Uruguay", "par": "Paraguay",
    "per": "Peru", "ecu": "Ecuador", "bol": "Bolivia", "ven": "Venezuela", "ksa": "Saudi Arabia",
    "uae": "United Arab Emirates", "qat": "Qatar", "egy": "Egypt", "mar": "Morocco",
    "tun": "Tunisia", "alg": "Algeria", "rsa": "South Africa", "nga": "Nigeria", "gha": "Ghana",
    "ken": "Kenya", "civ": "Cote d'Ivoire", "cmr": "Cameroon", "sen": "Senegal", "isr": "Israel",
    "uefa": "Europe", "caf": "Africa", "concacaf": "North America", "conmebol": "South America",
    "afc": "Asia", "fifa": "World", "aus": "Australia", "jpn": "Japan", "kor": "South Korea",
    "chn": "China", "ind": "India", "idn": "Indonesia", "tha": "Thailand", "irn": "Iran",
    "cyp": "Cyprus", "mlt": "Malta", "isl": "Iceland", "est": "Estonia", "lva": "Latvia",
    "ltu": "Lithuania", "geo": "Georgia", "arm": "Armenia", "aze": "Azerbaijan", "kaz": "Kazakhstan",
    "crc": "Costa Rica", "hon": "Honduras", "gua": "Guatemala", "slv": "El Salvador",
    "pan": "Panama", "jam": "Jamaica", "tri": "Trinidad and Tobago", "nzl": "New Zealand",
}


def get(url, tries=4):
    req = urllib.request.Request(url, headers=UA)
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def probe(entry):
    slug = entry.get("slug")
    if not slug:
        return None
    st = get("https://site.api.espn.com/apis/v2/sports/soccer/%s/standings" % slug)
    # Sum the groups: a competition whose table is split into 4-team groups
    # (the African club cups, for one) has a complete table and would still
    # fail a largest-single-group test, so it would be dropped as a shell.
    rows = 0
    for ch in (st or {}).get("children") or []:
        rows += len(((ch.get("standings") or {}).get("entries") or []))
    sb = get("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%d&limit=1000"
             % (slug, datetime.date.today().year))
    fx = len((sb or {}).get("events") or [])
    parts = slug.split(".")
    tier = None
    for p in parts[1:]:
        if p.isdigit():
            tier = int(p)
    return {
        "code": slug,
        "name": entry.get("name") or slug,
        "country": COUNTRY.get(parts[0], parts[0].upper()),
        "tier": tier,
        "women": ("w." in slug) or slug.endswith(".w") or "nwsl" in slug or "wwc" in slug,
        "rows": rows,
        "fixtures": fx,
    }


def main():
    dd = get(DROPDOWN) or {}
    leagues = dd.get("leagues") or []
    print("dropdown lists %d competitions" % len(leagues))
    out = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        for r in ex.map(probe, leagues):
            if r:
                out.append(r)
    kept = [r for r in out if r["rows"] >= 6 and r["fixtures"] >= 20]
    shells = [r for r in out if (r["rows"] >= 6) != (r["fixtures"] >= 20)]
    # Say out loud what was thrown away and why. A filter that drops real data
    # silently did exactly that to the two African club cups.
    dropped = [r for r in out if r["rows"] < 6 or r["fixtures"] < 20]
    print("kept %d, dropped %d" % (len(kept), len(dropped)))
    for r in sorted(dropped, key=lambda r: -(r["fixtures"] or 0))[:25]:
        why = []
        if r["rows"] < 6:
            why.append("table rows %d < 6" % r["rows"])
        if r["fixtures"] < 20:
            why.append("fixtures %d < 20" % r["fixtures"])
        print("  drop %-24s %-26s %s" % (r["code"], (r["name"] or "")[:26], ", ".join(why)))
    excluded = [r for r in kept if r["country"] in EXCLUDED_COUNTRIES]
    kept = [r for r in kept if r["country"] not in EXCLUDED_COUNTRIES]

    old = {}
    if os.path.exists(CATALOG):
        for row in json.load(open(CATALOG, encoding="utf-8")):
            if row.get("ar"):
                old[row["code"]] = row["ar"]
    for r in kept:
        if r["code"] in old:
            r["ar"] = old[r["code"]]
    kept.sort(key=lambda r: (r["country"], r["tier"] or 9, r["code"]))
    for r in kept:
        r.pop("rows", None)
        r.pop("fixtures", None)
    json.dump(kept, open(CATALOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("kept %d, dropped %d half-formed, %d excluded by country"
          % (len(kept), len(shells), len(excluded)))
    for r in shells:
        print("  half-formed: %-28s %d rows, %d fixtures" % (r["code"], r["rows"], r["fixtures"]))
    for r in excluded:
        print("  excluded:    %-28s %s" % (r["code"], r["country"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
