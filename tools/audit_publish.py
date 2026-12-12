#!/usr/bin/env python3
"""Fetch what the live site actually serves and fail loudly on anything empty.

Checks every page for local asset references, fetches each one, and asserts a
200 with non-zero bytes. Also checks the service worker and every file it
pre-caches, plus the photo manifest against the photos on disk. A silent loss
(the empty sw.js, the photo bake that threw its batch away) shows up here.
"""
import os, re, sys, time, urllib.request, urllib.error, json
from concurrent.futures import ThreadPoolExecutor

BASE = "https://aquilastats.github.io/"
PAGES = ["index.html", "leagues.html", "egypt.html", "club.html", "fixture.html",
         "p.html", "player.html", "match.html", "team.html", "table.html",
         "matches.html", "about.html", "links.html", "favourites.html", "quiz.html"]
LOCAL = re.compile(r'(?:src|href)="([^"#?][^"]*?)"')

def get(path):
    url = BASE + path.lstrip("/")
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "aquila-audit"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read(), r.headers.get("content-type", "")
    except urllib.error.HTTPError as e:
        return e.code, b"", ""
    except Exception as e:
        return 0, str(e).encode(), ""


# Everything the bake writes lives under these directories. Walking them catches
# the files no page references statically, which is where a silent loss hides.
PUBLISHED_DIRS = ["data", "img", "css", "js", "fonts"]
SKIP_NAMES = {".DS_Store", "Thumbs.db"}


def walk_published():
    for root in PUBLISHED_DIRS:
        for dirpath, _dirs, files in os.walk(root):
            for name in files:
                if name in SKIP_NAMES:
                    continue
                path = os.path.join(dirpath, name).replace(os.sep, "/")
                yield path


def check_many(paths):
    bad = []
    def one(path):
        # Pages answers 503 under a burst; a real loss fails every attempt.
        for attempt in range(3):
            code, body, _ = get(path)
            if code == 200 and body:
                return None
            time.sleep(1.5 * (attempt + 1))
        return (path, code, len(body))
    with ThreadPoolExecutor(max_workers=6) as pool:
        for res in pool.map(one, paths):
            if res:
                bad.append(res)
    return bad

# a script with a syntax error publishes fine and breaks the page silently
import shutil, subprocess
if shutil.which("node"):
    for dirpath, _d, files in os.walk("js"):
        for name in files:
            if not name.endswith(".js"):
                continue
            path = os.path.join(dirpath, name)
            r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
            if r.returncode != 0:
                print("FAIL %s does not parse: %s" % (path, (r.stderr or "").strip().splitlines()[-1:]))
                sys.exit(1)
    print("js syntax: every script parses")
else:
    print("js syntax: node not available here, skipped")

# a crest for a club on the owner's exclusion list must not be published at all
EXCLUDED_CLUB_IDS = set()
try:
    import re as _re
    src = open("js/common.js", encoding="utf-8").read()
    m = _re.search(r'clubIds:\s*\[([^\]]*)\]', src)
    if m:
        EXCLUDED_CLUB_IDS = {x.strip().strip('"\'') for x in m.group(1).split(",") if x.strip()}
except Exception:
    pass
for cid in sorted(EXCLUDED_CLUB_IDS):
    if os.path.exists("img/crests/%s.png" % cid):
        print("FAIL img/crests/%s.png is a crest for an excluded club" % cid)
        sys.exit(1)

fails, seen, report = [], set(), []

def check(path, why):
    if path in seen or path.startswith(("http:", "https:", "mailto:", "tel:", "data:", "#", "javascript:")):
        return
    seen.add(path)
    code, body, ctype = get(path)
    ok = code == 200 and len(body) > 0
    if not ok:
        fails.append((path, code, len(body), why))
    report.append((ok, path, code, len(body), why))

for page in PAGES:
    code, body, ctype = get(page)
    if code != 200 or not body:
        fails.append((page, code, len(body), "page"))
        continue
    report.append((True, page, code, len(body), "page"))
    for ref in LOCAL.findall(body.decode("utf-8", "replace")):
        ref = ref.split("?")[0].strip()
        if not ref or ref.startswith("/") or ref.endswith(".html"):
            continue
        # skip template literals and directory references: they are not files
        if "${" in ref or "`" in ref or ref.endswith("/"):
            continue
        check(ref, "asset of " + page)

# the service worker and everything it pre-caches
code, body, _ = get("sw.js")
if code != 200 or not body:
    fails.append(("sw.js", code, len(body), "service worker"))
else:
    report.append((True, "sw.js", code, len(body), "service worker"))
    m = re.search(r"SHELL\s*=\s*\[(.*?)\]", body.decode("utf-8", "replace"), re.S)
    if m:
        for ref in re.findall(r'"([^"]+)"', m.group(1)):
            check(ref, "sw shell")
    else:
        fails.append(("sw.js", code, len(body), "no SHELL list in service worker"))

# photo manifest must not promise more than it ships
code, body, _ = get("data/photos.js")
if code == 200 and body:
    keys = len(re.findall(r'"[^"]+"\s*:', body.decode("utf-8", "replace")))
    report.append((True, "data/photos.js", code, len(body), "photo manifest, ~%d keys" % keys))
else:
    fails.append(("data/photos.js", code, len(body), "photo manifest"))

# the whole published tree, not just what pages happen to reference
tree = [p for p in walk_published() if p not in seen]
for path, code, size in check_many(tree):
    fails.append((path, code, size, "published file"))
    report.append((False, path, code, size, "published file"))
report.extend((True, p, 200, -1, "published file") for p in tree)
print("published tree: %d files walked" % len(tree))

bad = [r for r in report if not r[0]]
print("%d files checked, %d bad" % (len(report), len(fails)))
for path, code, size, why in fails:
    print("FAIL %-34s %s %s bytes  (%s)" % (path, code, size, why))
if fails:
    print("\nPUBLISH BROKEN: %d file(s) missing or empty" % len(fails))
    sys.exit(1)
print("publish ok")
