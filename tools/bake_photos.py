#!/usr/bin/env python3
"""Player photos from Wikimedia Commons, self-hosted.

Only free-licensed lead images are used: the Wikipedia API is asked for page images with
pilicense=free, so a fair-use photo on an article is never taken. Every downloaded file keeps
its author and licence, written into data/photos.js and shown on the player page. Players with
no free image keep the silhouette.
"""
import argparse, glob, json, os, re, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "img", "photos")
DATA = os.path.join(ROOT, "data", "photos.js")
CACHE = os.path.join(ROOT, "tools", "photos_cache.json")
UA = "aquila-site-photos/1.0 (+static site; Wikimedia Commons)"
EN = "https://en.wikipedia.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"


def api(base, params, tries=3):
    params = dict(params)
    params.setdefault("format", "json")
    params.setdefault("formatversion", "2")
    url = base + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=45))
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 + i * 3)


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


# Owner instruction: no Israeli player names or photos on the site, so the photo
# queue never spends a Wikimedia request on one.
EXCLUDED_NATIONALITIES = {"Israel"}
try:
    EXCLUDED_IDS = set(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  "excluded_ids.json"), encoding="utf-8")).get("players") or [])
except Exception:
    EXCLUDED_IDS = set()


def squads():
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.sq.js"))):
        code = os.path.basename(path)[:-6]
        raw = open(path, encoding="utf-8").read()
        m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
        if not m:
            continue
        d = json.loads(m.group(1))
        for team in d.values():
            for p in team.get("players") or []:
                if p.get("n") and p.get("id"):
                    if p.get("nat") in EXCLUDED_NATIONALITIES or str(p.get("id")) in EXCLUDED_IDS:
                        continue
                    out.append((code, str(p["id"]), p["n"]))
    return out


def fifa_rows():
    out = []
    path = os.path.join(ROOT, "data", "egypt_stats.js")
    if not os.path.exists(path):
        return out
    raw = open(path, encoding="utf-8").read()
    m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
    if not m:
        return out
    d = json.loads(m.group(1))
    for pl in d.get("players") or []:
        if pl.get("n"):
            out.append(("egy", pl["id"], pl["n"]))
    return out


def phase_map(rows):
    cache = load(CACHE, {})
    names = sorted({n for _, _, n in rows})
    todo = [n for n in names if n not in cache]
    print("names", len(names), "to resolve", len(todo))
    for i in range(0, len(todo), 40):
        chunk = todo[i:i + 40]
        try:
            d = api(EN, {"action": "query", "titles": "|".join(chunk), "prop": "pageimages",
                         "piprop": "thumbnail|name", "pithumbsize": "240", "pilicense": "free",
                         "redirects": "1"})
        except Exception as e:
            print("batch failed", e); continue
        q = d.get("query") or {}
        norm = {}
        for k in ("normalized", "redirects"):
            for x in q.get(k) or []:
                norm[x["from"]] = x["to"]
        by_title = {}
        for p in q.get("pages") or []:
            if p.get("missing"):
                continue
            th = p.get("thumbnail") or {}
            if th.get("source"):
                by_title[p["title"]] = {"thumb": th["source"], "file": p.get("pageimage") or ""}
        for name in chunk:
            hit = by_title.get(norm.get(name, name)) or by_title.get(name)
            cache[name] = hit or {}
        save(CACHE, cache)
        print("mapped", min(i + 40, len(todo)), "/", len(todo), flush=True)
    have = sum(1 for v in cache.values() if v)
    print("with a free image:", have, "of", len(cache))


def phase_credit(cache):
    files = sorted({v["file"] for v in cache.values() if v.get("file") and not v.get("lic")})
    print("files needing credit", len(files))
    fails = 0
    for i in range(0, len(files), 40):
        chunk = files[i:i + 40]
        try:
            d = api(COMMONS, {"action": "query", "titles": "|".join("File:" + f for f in chunk),
                              "prop": "imageinfo", "iiprop": "extmetadata|url"})
        except Exception as e:
            print("credit batch failed", e)
            fails += 1
            if fails >= 3:
                print("credit pass stopped: %d batches in a row failed, likely throttled" % fails)
                break
            time.sleep(10 * fails)
            continue
        fails = 0
        got = {}
        for p in (d.get("query") or {}).get("pages") or []:
            ii = (p.get("imageinfo") or [{}])[0]
            md = ii.get("extmetadata") or {}
            def g(k):
                v = (md.get(k) or {}).get("value") or ""
                return re.sub(r"<[^>]+>", "", v).strip()
            got[p["title"].replace("File:", "")] = {"by": g("Artist")[:80], "lic": g("LicenseShortName")[:40]}
        for v in cache.values():
            if v.get("file") in got and not v.get("lic"):
                v.update(got[v["file"]])
        save(CACHE, cache)
    print("credited")


def phase_download(rows, all_rows=None):
    cache = load(CACHE, {})
    os.makedirs(OUT, exist_ok=True)
    out = load(DATA.replace(".js", ".json"), {})
    # The .json companion is only a working copy; if it has fallen behind the
    # published file, the published file wins. Losing entries here would drop
    # photos that are already on the site.
    try:
        pub = re.search(r"window\.AQ_PHOTOS=(\{.*?\});\n", open(DATA, encoding="utf-8").read(), re.S)
        if pub:
            published = json.loads(pub.group(1))
            if len(published) > len(out):
                out = published
    except Exception:
        pass
    n = 0
    for code, pid, name in rows:
        ent = cache.get(name) or {}
        if not ent.get("thumb"):
            continue
        ext = os.path.splitext(urllib.parse.urlparse(ent["thumb"]).path)[1].lower() or ".jpg"
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            ext = ".jpg"
        fn = "%s-%s%s" % (code.replace(".", "-"), pid, ext)
        dest = os.path.join(OUT, fn)
        key = code + ":" + pid
        if not os.path.exists(dest):
            ok = False
            for attempt in range(3):
                try:
                    req = urllib.request.Request(ent["thumb"], headers={"User-Agent": UA})
                    raw = urllib.request.urlopen(req, timeout=45).read()
                    open(dest, "wb").write(raw)
                    n += 1
                    ok = True
                    time.sleep(0.4)
                    break
                except urllib.error.HTTPError as e:
                    if e.code == 429:
                        time.sleep(5 + 10 * attempt)
                        continue
                    print("download failed", name, e)
                    break
                except Exception as e:
                    print("download failed", name, e)
                    break
            if not ok:
                continue
        out[key] = {"src": "img/photos/" + fn, "by": ent.get("by", ""), "lic": ent.get("lic", "")}
        if n and n % 100 == 0:
            save(DATA.replace(".js", ".json"), out)
    save(DATA.replace(".js", ".json"), out)
    byname = {}
    # The name index must cover every player, not only this run's slice.
    for code, pid, name in (all_rows if all_rows else rows):
        key = code + ":" + pid
        if key in out and name:
            byname[name.strip().lower()] = out[key]
    js = "window.AQ_PHOTOS=%s;\nwindow.AQ_PHOTOS_BYNAME=%s;\n" % (
        json.dumps(out, ensure_ascii=False, separators=(",", ":")),
        json.dumps(byname, ensure_ascii=False, separators=(",", ":")))
    open(DATA, "w").write(js)
    print("downloaded", n, "photos;", len(out), "players with a photo of", len(rows))


def appearances():
    """Minutes are not in the feed, so appearances stand in for them: the players
    who actually play are the ones worth a Wikimedia request first."""
    apps = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.md.js"))):
        code = os.path.basename(path)[:-6]
        raw = open(path, encoding="utf-8").read()
        m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
        if not m:
            continue
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        for match in d.values():
            for side in match.get("sides") or []:
                for p in side.get("xi") or []:
                    pid = str(p.get("id") or "")
                    if not pid:
                        continue
                    key = code + ":" + pid
                    apps[key] = apps.get(key, 0) + int(((p.get("s") or {}).get("appearances") or 0))
    return apps


def has_photo(code, pid):
    return bool(glob.glob(os.path.join(OUT, "%s-%s.*" % (code.replace(".", "-"), pid))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["map", "credit", "download", "all"], default="all")
    ap.add_argument("--only", default="", help="limit the download phase to these competition codes, comma separated")
    ap.add_argument("--limit", type=int, default=85,
                    help="most new photos to fetch in one run; 85 keeps the daily total near the 600 we settled on")
    a = ap.parse_args()
    rows = squads() + fifa_rows()
    if a.phase in ("map", "all"):
        phase_map(rows)
    cache = load(CACHE, {})
    if a.phase in ("download", "all"):
        sel = [r for r in rows if not a.only or r[0] in a.only.split(",")]
        sel = [r for r in sel if not has_photo(r[0], r[1])]
        # Only candidates the map phase actually found an image for. Without this
        # the slice spends its budget on the highest-appearance names that have no
        # free image at all and downloads nothing, while a thousand mapped photos
        # sit unused behind them.
        cache = load(CACHE, {})
        # A photo without its author and licence is a photo we cannot credit, so a
        # candidate is only offered once the credit pass has reached it.
        sel = [r for r in sel if (cache.get(r[2]) or {}).get("thumb") and (cache.get(r[2]) or {}).get("lic")]
        apps = appearances()
        sel.sort(key=lambda r: -apps.get(r[0] + ":" + r[1], 0))
        sel = sel[:a.limit]
        print("photo slice: %d candidates this run, ordered by appearances" % len(sel))
        phase_download(sel, rows)
    # Credits last: the Commons API throttles hard, and a throttled credit pass
    # must not be able to starve the downloads that are already credited.
    if a.phase in ("credit", "all"):
        phase_credit(load(CACHE, {}))


if __name__ == "__main__":
    main()
