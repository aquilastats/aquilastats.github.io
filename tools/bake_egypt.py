#!/usr/bin/env python3
"""Bake the Egyptian Premier League table from Wikipedia.

The Egyptian league has no free fixture feed, so this page is a table only:
standings and top scorers, taken from the English Wikipedia article and labelled
as editor-updated on the page. No fixtures ahead, no live scores, no estimates.

  python3 tools/bake_egypt.py
"""
import json, os, re, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "egypt.js")
PAGE = "2026–27 Egyptian Premier League"
UA = "aquila-site-bake/1.0 (+static site snapshot)"

AR = {
    "Al Ahly": "الأهلي", "Zamalek": "الزمالك", "Pyramids": "بيراميدز", "Ceramica Cleopatra": "سيراميكا كليوباترا",
    "Al Ittihad Alexandria": "الاتحاد السكندري", "Al Mokawloon Al Arab": "المقاولون العرب", "Modern Sport": "مودرن سبورت",
    "ENPPI": "إنبي", "El Sharkia Enppi": "الشرقية إنبي", "Al Masry": "المصري", "Smouha": "سموحة", "ZED": "زد",
    "El Gouna": "الجونة", "Ghazl El Mahalla": "غزل المحلة", "Aswan": "أسوان", "National Bank of Egypt": "البنك الأهلي",
    "Tala'ea El Gaish": "طلائع الجيش", "Wadi Degla": "وادي دجلة", "El Qanah": "القناة", "Asyut Petroleum": "بترول أسيوط",
    "Baladiyat El Mahalla": "بلدية المحلة", "Montakhab El Suez Petrojet": "بتروجت", "Abou Qir": "أبو قير للأسمدة", "Al Ittihad": "الاتحاد السكندري", "Pyramids": "بيراميدز",
    "Zamalek": "الزمالك", "Al Ahly": "الأهلي", "Ceramica Cleopatra": "سيراميكا كليوباترا", "El Gouna": "الجونة",
    "Al Masry": "المصري", "Smouha": "سموحة", "Modern Sport": "مودرن سبورت", "Al Mokawloon Al Arab": "المقاولون العرب",
    "ZED": "زد", "Ghazl El Mahalla": "غزل المحلة", "Aswan": "أسوان", "ENPPI": "إنبي", "Tala'ea El Gaish": "طلائع الجيش",
    "Wadi Degla": "وادي دجلة", "El Qanah": "القناة", "Asyut Petroleum": "بترول أسيوط", "National Bank of Egypt": "البنك الأهلي", "Ismaily": "الإسماعيلي", "Pharco": "فاركو", "Future": "فيوتشر",
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return json.load(urllib.request.urlopen(req, timeout=45))


def clean(s):
    s = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\{\{flagicon[^}]*\}\}", "", s)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"<ref[^>]*/>", "", s)
    return re.sub(r"\s+", " ", s).strip(" |")


def parse_table(wt):
    i = wt.find("Sports table")
    if i < 0:
        return None
    block = wt[i:]
    end = block.find("\n}}")
    block = block[:end] if end > 0 else block[:8000]
    fields = {}
    for line in block.split("\n"):
        if not line.startswith("|"):
            continue
        for part in line.lstrip("|").split("|"):
            if "=" in part:
                k, v = part.split("=", 1)
                fields.setdefault(k.strip(), v.strip())
    for k in list(fields):
        if re.match(r"^(win|draw|loss|gf|ga)_", k):
            fields[k] = re.sub(r"[^0-9-]", "", fields[k]) or "0"
    order = [x.strip() for x in fields.get("team_order", "").split(",") if x.strip()]
    rows = []
    for n, ab in enumerate(order, 1):
        def g(k):
            try:
                return int(re.sub(r"[^0-9-]", "", fields.get("%s_%s" % (k, ab), "0")) or 0)
            except Exception:
                return 0
        w, d, l = g("win"), g("draw"), g("loss")
        gf, ga = g("gf"), g("ga")
        mraw = re.search(r"\|name_%s\s*=\s*([^\n]*)" % re.escape(ab), block)
        raw = mraw.group(1) if mraw else fields.get("name_%s" % ab, ab)
        m = re.match(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", raw)
        name = clean(m.group(2) or m.group(1)) if m else clean(raw)
        rows.append({"r": n, "t": ab, "n": name, "ar": AR.get(name, ""), "p": w + d + l, "w": w, "d": d, "l": l,
                     "gf": gf, "ga": ga, "gd": gf - ga, "pts": 3 * w + d,
                     "note": ""})
    return {"rows": rows, "update": fields.get("update", ""), "source": clean(fields.get("source", "")),
            "section": fields.get("section", "")}


def parse_scorers(wt):
    j = wt.find("Top scorers")
    if j < 0:
        return []
    block = wt[j:]
    k = block.find("\n|}")
    block = block[:k] if k > 0 else block[:6000]
    rows = re.split(r"\n\|-", block)[1:]
    out, goals = [], None
    for seg in rows:
        cells = []
        for line in seg.split("\n"):
            line = line.strip()
            if not line.startswith("|") or line.startswith("|}"):
                continue
            c = line[1:].strip()
            c = re.sub(r"^(align=\w+|rowspan=\d+|colspan=\d+|style=[^|]*)\|", "", c).strip()
            cells.append(c)
        nums = [int(c) for c in cells if re.fullmatch(r"\d+", c)]
        texts = [clean(c) for c in cells if not re.fullmatch(r"\d+", c) and clean(c)]
        player = texts[0] if texts else None
        club = texts[1] if len(texts) > 1 else ""
        g = nums[1] if len(nums) > 1 else (nums[0] if len(nums) == 1 and len(cells) > 2 else None)
        if player:
            if g is None:
                g = goals
            goals = g
            out.append({"n": player, "c": club, "v": g if g is not None else ""})
    return [x for x in out if x["n"]][:15]


CACHE = os.path.join(ROOT, "tools", "egypt_wikitext.txt")


def wikitext():
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "parse", "page": PAGE, "prop": "wikitext", "format": "json", "formatversion": "2"})
    try:
        wt = get(url)["parse"]["wikitext"]
        open(CACHE, "w").write(wt)
        return wt
    except Exception as e:
        print("wikipedia fetch failed (%s); using the cached copy" % e)
        return open(CACHE).read()


def main():
    wt = wikitext()
    tb = parse_table(wt)
    if not tb or not tb["rows"]:
        print("could not parse the table; nothing written")
        sys.exit(1)
    data = {"name": "Egyptian Premier League", "ar": "الدوري المصري", "season": "2026–27",
            "updated": tb["update"], "source": tb["source"], "section": tb["section"],
            "rows": tb["rows"], "scorers": parse_scorers(wt), "editor": True}
    js = "window.AQ_EGYPT=%s;\n" % json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    old = open(OUT).read() if os.path.exists(OUT) else ""
    if old == js:
        print("unchanged")
        return
    open(OUT, "w").write(js)
    print("wrote", OUT, len(tb["rows"]), "rows,", len(data["scorers"]), "scorers, update", tb["update"])


if __name__ == "__main__":
    main()
