#!/usr/bin/env python3
"""Resolve Arabic names for clubs and players from Wikipedia.

The site is bilingual, so the Arabic view needs Arabic names. Nothing here is transliterated
by machine: a name is only used when the English Wikipedia article with that exact title has an
Arabic Wikipedia article linked to it, and the Arabic title is taken from that link. Names with
no such link stay in Latin script on the Arabic page.

  python3 tools/bake_ar_names.py            # resolve what is missing
  python3 tools/bake_ar_names.py --report   # coverage only

Cache: tools/ar_names_cache.json. bake_leagues.py reads the cache and never calls out itself,
so the scheduled bake stays cheap.
"""
import argparse, glob, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "ar_names_cache.json")
API = "https://en.wikipedia.org/w/api.php"
UA = "aquila-site-names/1.0 (+static site; Wikipedia langlinks)"

sys.path.insert(0, os.path.join(ROOT, "tools"))
from bake_leagues import AR_CLUBS  # noqa: E402


def api(params, tries=4):
    """One API call. Raises on failure.

    It must raise rather than return an empty body: an empty body means "no Arabic name",
    and caching that from a 429 would write "Wikipedia has no Arabic article for Mbappé"
    when what happened was a rate limit. A failed batch is left uncached and retried later.
    """
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"user-agent": UA, "accept": "application/json"})
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = e
            wait = 5 * (i + 1)
            try:
                wait = max(wait, int(e.headers.get("retry-after") or 0) + 1)
            except Exception:
                pass
            if e.code in (429, 403, 503):
                time.sleep(wait)
                continue
            raise
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    raise last if last else RuntimeError("wikipedia request failed")


def load_cache():
    try:
        with open(CACHE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_cache(c):
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(dict(sorted(c.items())), f, ensure_ascii=False, indent=0)


def wanted():
    clubs, players, headline = set(), set(), set()
    for path in glob.glob(os.path.join(ROOT, "data", "leagues", "*.js")):
        if os.path.basename(path) == "index.js":
            continue
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
        if not m:
            continue
        d = json.loads(m.group(1))
        for t in (d.get("teams") or {}).values():
            if t.get("n"):
                clubs.add(t["n"])
        for key in ("scorers", "assists"):
            for p in d.get(key) or []:
                if p.get("n"):
                    players.add(p["n"])
                    headline.add(p["n"])
    for path in glob.glob(os.path.join(ROOT, "data", "leagues", "*.sq.js")):
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
        if not m:
            continue
        d = json.loads(m.group(1))
        for team in d.values():
            for p in team.get("players") or []:
                if p.get("n"):
                    players.add(p["n"])
    return clubs, players, headline


def langlinks(titles, on_chunk=None):
    """title on English Wikipedia -> Arabic title, for titles that exist and have an arwiki link."""
    out, norm, settled = {}, {}, set()
    for i in range(0, len(titles), 20):
        chunk = titles[i:i + 20]
        try:
            d = api({"action": "query", "titles": "|".join(chunk), "prop": "langlinks", "lllang": "ar",
                     "redirects": 1, "format": "json", "formatversion": 2})
        except Exception as e:
            print("  batch %d failed, left unresolved: %s" % (i // 20, e))
            time.sleep(3)
            continue
        time.sleep(1.0)  # pacing: this API throttles bursts
        settled.update(chunk)
        q = d.get("query") or {}
        for n in q.get("normalized") or []:
            norm[n["from"]] = n["to"]
        for r in q.get("redirects") or []:
            norm[r["from"]] = r["to"]
        for p in q.get("pages") or []:
            title = p.get("title")
            ll = ((p.get("langlinks") or [{}])[0] or {}).get("title")
            if title and ll:
                out[title] = ll
        # map the names we asked for back through normalisation and redirects
        for name in chunk:
            t = norm.get(name, name)
            if t in out:
                out.setdefault(name, out[t])
        if on_chunk:
            # hand back what this chunk settled, so an interrupted run keeps its work
            part = {}
            for name in chunk:
                ar = out.get(name) or out.get(norm.get(name, name))
                if ar:
                    part[name] = ar
            on_chunk(part, i)
    return out, settled


def resolve(names, label):
    cache = load_cache()
    todo = sorted(n for n in names if n not in AR_CLUBS and n not in cache)
    if not todo:
        print("%s: nothing left" % label)
        return 0
    def keep(part, i):
        cache.update(part)
        if (i // 20) % 10 == 9:
            save_cache(cache)

    got, settled = langlinks(todo, keep)
    found = 0
    for n in todo:
        if n not in settled:
            continue  # batch failed: leave it uncached so the next run asks again
        ar = got.get(n)
        cache[n] = ar or ""
        if ar:
            found += 1
    save_cache(cache)
    print("%s: resolved %d of %d" % (label, found, len(todo)))
    for n in sorted(todo):
        if cache.get(n):
            print("  %-34s -> %s" % (n, cache[n]))
    return found


def seed_from_published():
    """Refill the local cache from the site's own published data files.

    The cache is git-ignored (a public repo must not carry a list of names), so a
    fresh checkout starts empty and bake_leagues.py would drop the Arabic names it
    already had. Those names are already published on the site in data/leagues, so
    reading them back costs nothing and exposes nothing new. Only names the site
    already shows in Arabic are seeded; anything else still needs Wikipedia.
    """
    cache = load_cache()
    added = 0
    def load(p):
        with open(p, "r", encoding="utf-8") as f:
            raw = f.read()
        m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
        if not m:
            return None
        try:
            return json.loads(m.group(1))
        except ValueError:
            return None
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.js"))):
        b = os.path.basename(path)
        if b in ("index.js", "today.js"):
            continue
        d = load(path)
        if not isinstance(d, dict):
            continue
        for t in (d.get("teams") or {}).values():
            if t.get("n") and t.get("ar") and not cache.get(t["n"]):
                cache[t["n"]] = t["ar"]; added += 1
        for key in ("scorers", "assists"):
            for r in d.get(key) or []:
                if r.get("n") and r.get("ar") and not cache.get(r["n"]):
                    cache[r["n"]] = r["ar"]; added += 1
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.sq.js"))):
        d = load(path)
        if not isinstance(d, dict):
            continue
        for team in d.values():
            for pl in team.get("players") or []:
                if pl.get("n") and pl.get("ar") and not cache.get(pl["n"]):
                    cache[pl["n"]] = pl["ar"]; added += 1
    if added:
        save_cache(cache)
    print("seed_from_published: %d names added, cache now %d" % (added, len(cache)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed-from-published", action="store_true",
                    help="refill the local cache from the site's own published data, then exit")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--what", choices=["clubs", "scorers", "players", "all"], default="all",
                    help="scorers is the names on scorer and assist lists, the ones a reader reads")
    args = ap.parse_args()
    if args.seed_from_published:
        seed_from_published()
        return
    clubs, players, headline = wanted()
    cache = load_cache()
    if args.report:
        for label, names in (("clubs", clubs), ("players", players)):
            have = sorted(n for n in names if AR_CLUBS.get(n) or cache.get(n))
            missing = sorted(n for n in names if not (AR_CLUBS.get(n) or cache.get(n)))
            print("%s: %d/%d have Arabic names" % (label, len(have), len(names)))
            if missing:
                print("  missing:", ", ".join(missing[:100]))
        return
    if args.what in ("clubs", "all"):
        resolve(clubs, "clubs")
    if args.what in ("scorers", "all"):
        resolve(headline, "scorers")
    if args.what in ("players", "all"):
        resolve(players, "players")


if __name__ == "__main__":
    main()
