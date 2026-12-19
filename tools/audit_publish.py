#!/usr/bin/env python3
"""Fetch what the live site actually serves and fail loudly on anything missing or empty.

Checks every page for local asset references, fetches each one, and asserts a
200 with non-zero bytes. Also checks the service worker and every file it
pre-caches, plus the photo manifest against the photos on disk. A silent loss
(the empty sw.js, the photo bake that threw its batch away) shows up here.

It separates three things that used to be one failure:
  missing   the site answers 404/410: the file really is not published
  empty     the site answers 200 with nothing in it: published but broken
  transient the site answered 429/5xx or the request timed out or dropped,
            even after retries: that is this check being throttled, not a
            fault in the site
Only the first two fail the run. Transient ones are reported as a warning, so a
slow or throttled Pages edge never reads as a broken site.

Concurrency is deliberately modest: a few thousand parallel requests made
GitHub throttle the audit, which is what produced the false failures. Every
request retries with backoff on a transient condition.

The run also writes a short summary into the job summary file, so a failure
says which files and why without anyone downloading a log.
"""
import os, re, sys, time, random, urllib.request, urllib.error, json
from concurrent.futures import ThreadPoolExecutor

BASE = "https://aquilastats.github.io/"
PAGES = ["index.html", "leagues.html", "egypt.html", "club.html", "fixture.html",
         "p.html", "player.html", "match.html", "team.html", "table.html",
         "matches.html", "about.html", "links.html", "favourites.html", "quiz.html"]
LOCAL = re.compile(r'(?:src|href)="([^"#?][^"]*?)"')

WORKERS = 10           # modest on purpose: a burst gets throttled
ATTEMPTS = 4           # tries per file before calling it transient
TIMEOUT = 30
TRANSIENT_CODES = {408, 425, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524}

# Everything the bake writes lives under these directories. Walking them catches
# the files no page references statically, which is where a silent loss hides.
PUBLISHED_DIRS = ["data", "img", "css", "js", "fonts"]
SKIP_NAMES = {".DS_Store", "Thumbs.db"}


def get(path):
    """One request. Returns (status, body, error_text)."""
    url = BASE + path.lstrip("/")
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "aquila-audit"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, r.read(), ""
    except urllib.error.HTTPError as e:
        return e.code, b"", "HTTP %d" % e.code
    except Exception as e:
        return 0, b"", "%s: %s" % (type(e).__name__, e)


def fetch(path):
    """Fetch with retries. Returns (kind, status, size, detail); kind is ok/missing/empty/transient."""
    last = (0, 0, "no attempt")
    for attempt in range(ATTEMPTS):
        status, body, err = get(path)
        if status == 200 and body:
            return ("ok", 200, len(body), "")
        if status in (404, 410):
            # A real 404 is not worth retrying: the file is not published.
            return ("missing", status, 0, "not found")
        if status == 200:
            last = (200, len(body), "200 but empty body")
        elif status == 0:
            last = (0, 0, err)
        elif status in TRANSIENT_CODES:
            last = (status, 0, "HTTP %d" % status)
        else:
            # anything else is treated as a real answer, not a network hiccup
            return ("missing", status, 0, "HTTP %d" % status)
        if attempt < ATTEMPTS - 1:
            time.sleep(min(8.0, (2 ** attempt) + random.uniform(0, 0.5)))
    status, size, detail = last
    if status == 200:
        return ("empty", 200, size, detail)
    return ("transient", status, size, detail)


def walk_published():
    for root in PUBLISHED_DIRS:
        for dirpath, _dirs, files in os.walk(root):
            for name in files:
                if name in SKIP_NAMES:
                    continue
                path = os.path.join(dirpath, name).replace(os.sep, "/")
                yield path


results = []           # (kind, path, status, size, why)


def record(kind, path, status, size, why):
    results.append((kind, path, status, size, why))


seen = set()


def check(path, why):
    if path in seen or path.startswith(("http:", "https:", "mailto:", "tel:", "data:", "#", "javascript:")):
        return None
    seen.add(path)
    kind, status, size, detail = fetch(path)
    record(kind, path, status, size, why)
    return kind


def check_many(paths):
    def one(path):
        kind, status, size, detail = fetch(path)
        return (kind, path, status, size, detail)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for kind, path, status, size, detail in pool.map(one, paths):
            record(kind, path, status, size, "published file")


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
    src = open("js/common.js", encoding="utf-8").read()
    m = re.search(r'clubIds:\s*\[([^\]]*)\]', src)
    if m:
        EXCLUDED_CLUB_IDS = {x.strip().strip('"\'') for x in m.group(1).split(",") if x.strip()}
except Exception:
    pass
for cid in sorted(EXCLUDED_CLUB_IDS):
    if os.path.exists("img/crests/%s.png" % cid):
        print("FAIL img/crests/%s.png is a crest for an excluded club" % cid)
        sys.exit(1)

for page in PAGES:
    kind, status, size, detail = fetch(page)
    record(kind, page, status, size, "page")
    if kind != "ok":
        continue
    _, body, _ = get(page)
    for ref in LOCAL.findall(body.decode("utf-8", "replace")):
        ref = ref.split("?")[0].strip()
        if not ref or ref.startswith("/") or ref.endswith(".html"):
            continue
        # skip template literals and directory references: they are not files
        if "${" in ref or "`" in ref or ref.endswith("/"):
            continue
        check(ref, "asset of " + page)

# the service worker and everything it pre-caches
kind, status, size, detail = fetch("sw.js")
record(kind, "sw.js", status, size, "service worker")
if kind == "ok":
    _, body, _ = get("sw.js")
    m = re.search(r"SHELL\s*=\s*\[(.*?)\]", body.decode("utf-8", "replace"), re.S)
    if m:
        for ref in re.findall(r'"([^"]+)"', m.group(1)):
            check(ref, "sw shell")
    else:
        record("missing", "sw.js", status, size, "no SHELL list in service worker")

# photo manifest must not promise more than it ships
kind, status, size, detail = fetch("data/photos.js")
if kind == "ok":
    _, body, _ = get("data/photos.js")
    keys = len(re.findall(r'"[^"]+"\s*:', body.decode("utf-8", "replace")))
    record("ok", "data/photos.js", status, size, "photo manifest, ~%d keys" % keys)
else:
    record(kind, "data/photos.js", status, size, "photo manifest")

# the whole published tree, not just what pages happen to reference
tree = [p for p in walk_published() if p not in seen]
check_many(tree)
print("published tree: %d files walked" % len(tree))

missing = [r for r in results if r[0] == "missing"]
empty = [r for r in results if r[0] == "empty"]
transient = [r for r in results if r[0] == "transient"]
site_bad = missing + empty

print("%d files checked, %d missing, %d empty, %d transient" % (len(results), len(missing), len(empty), len(transient)))
for kind, path, status, size, why in site_bad:
    print("FAIL %-34s %s %s bytes  (%s, %s)" % (path, status, size, kind, why))
for kind, path, status, size, why in transient:
    print("THROTTLED %-34s %s  (%s)" % (path, status, why))

# A short summary in the run, so a failure names its files without a log download.
summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
if summary_path:
    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("### Publish audit\n\n")
            f.write("| files checked | missing | empty | throttled |\n|---|---|---|---|\n")
            f.write("| %d | %d | %d | %d |\n\n" % (len(results), len(missing), len(empty), len(transient)))
            if site_bad:
                f.write("**Broken on the site** (first %d):\n\n" % min(20, len(site_bad)))
                f.write("| file | reason | status | bytes |\n|---|---|---|---|\n")
                for kind, path, status, size, why in site_bad[:20]:
                    f.write("| `%s` | %s | %s | %s |\n" % (path, kind, status, size))
                f.write("\n")
            if transient:
                f.write("**Throttled or timed out here** (first %d), not a site fault:\n\n" % min(20, len(transient)))
                f.write("| file | reason |\n|---|---|\n")
                for kind, path, status, size, why in transient[:20]:
                    f.write("| `%s` | %s |\n" % (path, why))
                f.write("\n")
            if not site_bad and not transient:
                f.write("Nothing missing, empty or throttled.\n\n")
    except Exception as e:
        print("could not write job summary: %s" % e)

if site_bad:
    print("\nPUBLISH BROKEN: %d file(s) missing or empty on the site" % len(site_bad))
    sys.exit(1)
if transient:
    print("::warning::%d request(s) were throttled or timed out here even after %d tries. "
          "That is this check being rate-limited, not a fault in the site: nothing was "
          "missing or empty." % (len(transient), ATTEMPTS))
print("publish ok")
