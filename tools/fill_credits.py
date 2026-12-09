#!/usr/bin/env python3
"""Fill author and licence for every photo actually on disk, from the file's own
Commons metadata (extmetadata). Batched, throttled, resumable."""
import json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photos_js import names, load, CACHE, OUT  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "AquilaStats/1.0 (https://aquilastats.github.io/; site owner) python-urllib"
API = "https://commons.wikimedia.org/w/api.php"

def get(params, tries=4):
    params = dict(params); params.setdefault("format", "json"); params.setdefault("formatversion", "2")
    url = API + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=60))
        except Exception as e:
            print("retry", i, e); time.sleep(10 + 10 * i)
    return {}

def clean(v):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", v or "")).strip()

def main():
    cache = load(CACHE, {})
    have = set(os.listdir(OUT)) if os.path.isdir(OUT) else set()
    need = {}
    for code, pid, name in names():
        ent = cache.get(name) or {}
        if not ent.get("thumb"):
            continue
        ext = os.path.splitext(ent["thumb"].split("?")[0])[1].lower() or ".jpg"
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            ext = ".jpg"
        fn = "%s-%s%s" % (code.replace(".", "-"), pid, ext)
        if fn in have and ent.get("file") and not ent.get("lic"):
            need[ent["file"]] = name
    todo = sorted(need)
    print("downloaded files needing a credit:", len(todo))
    got = {}
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        d = get({"action": "query", "titles": "|".join("File:" + f for f in chunk),
                 "prop": "imageinfo", "iiprop": "extmetadata"})
        for p in (d.get("query") or {}).get("pages") or []:
            md = ((p.get("imageinfo") or [{}])[0].get("extmetadata") or {})
            got[p["title"].replace("File:", "").replace(" ", "_")] = {
                "by": clean((md.get("Artist") or {}).get("value"))[:90],
                "lic": (clean((md.get("LicenseShortName") or {}).get("value")) or clean((md.get("UsageTerms") or {}).get("value")))[:40]}
        print("batch", i // 50 + 1, "of", (len(todo) + 49) // 50, "->", len(got))
        time.sleep(2)
    n = 0
    for name, ent in cache.items():
        g = got.get((ent.get("file") or "").replace(" ", "_"))
        if g and not ent.get("lic") and (g.get("lic") or g.get("by")):
            ent["by"] = g.get("by", ""); ent["lic"] = g.get("lic", ""); n += 1
    json.dump(cache, open(CACHE, "w"), ensure_ascii=False, separators=(",", ":"))
    print("credited", n)

if __name__ == "__main__":
    main()
