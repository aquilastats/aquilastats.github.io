#!/usr/bin/env python3
"""Write data/photos.js from the downloaded files and the photo cache, so a partial
download run still produces a usable map. Includes a lowercase name index."""
import json, os, re, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "img", "photos")
DATA = os.path.join(ROOT, "data", "photos.js")
CACHE = os.path.join(ROOT, "tools", "photos_cache.json")

def load(p, d):
    try:
        return json.load(open(p))
    except Exception:
        return d

def names():
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.sq.js"))):
        code = os.path.basename(path)[:-6]
        raw = open(path, encoding="utf-8").read()
        m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
        if not m:
            continue
        for team in json.loads(m.group(1)).values():
            for p in team.get("players") or []:
                if p.get("n"):
                    out.append((code, str(p.get("id")), p["n"]))
    path = os.path.join(ROOT, "data", "egypt_stats.js")
    if os.path.exists(path):
        raw = open(path, encoding="utf-8").read()
        m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
        if m:
            for p in json.loads(m.group(1)).get("players") or []:
                if p.get("n"):
                    out.append(("egy", p["id"], p["n"]))
    return out

def main():
    cache = load(CACHE, {})
    out, byname = {}, {}
    have = {os.path.basename(f) for f in glob.glob(os.path.join(OUT, "*"))}
    for code, pid, name in names():
        ent = cache.get(name) or {}
        if not ent.get("thumb"):
            continue
        ext = os.path.splitext(ent["thumb"].split("?")[0])[1].lower() or ".jpg"
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            ext = ".jpg"
        fn = "%s-%s%s" % (code.replace(".", "-"), pid, ext)
        if fn not in have:
            continue
        rec = {"src": "img/photos/" + fn, "by": ent.get("by", ""), "lic": ent.get("lic", "")}
        out[code + ":" + str(pid)] = rec
        byname[name.strip().lower()] = rec
    js = ("/* Player photos, self-hosted from Wikimedia Commons (free lead images only). Do not edit by hand. */\n"
          "window.AQ_PHOTOS=%s;\nwindow.AQ_PHOTOS_BYNAME=%s;\n" % (
              json.dumps(out, ensure_ascii=False, separators=(",", ":")),
              json.dumps(byname, ensure_ascii=False, separators=(",", ":"))))
    open(DATA, "w").write(js)
    egy = sum(1 for k in out if k.startswith("egy:"))
    print("photos.js:", len(out), "players,", len(byname), "names,", egy, "Egyptian,", len(js) // 1024, "KB")

if __name__ == "__main__":
    main()
