#!/usr/bin/env python3
"""Wait until the live site is serving the bake stamp that is in the tree.

The audit job used to sleep a fixed 90 seconds and then judge the live site.
Pages often needs longer than that, so the audit failed on a site that was
perfectly fine and only a few minutes behind. This waits for the stamp the
bake wrote into data/data.js to appear on the live site, up to a limit, and
never fails the job itself: the audit that follows still decides.
"""
import re, sys, time, urllib.request

BASE = "https://aquilastats.github.io/"
LIMIT_SECONDS = 480
POLL_SECONDS = 15
STAMP = re.compile(r'"updated":"([^"]+)"')


def stamp_of(text):
    m = STAMP.search(text)
    return m.group(1) if m else None


def live_stamp():
    url = "%sdata/data.js?x=%d" % (BASE, int(time.time()))
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "aquila-audit"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return stamp_of(r.read().decode("utf-8", "replace"))
    except Exception as e:
        print("probe failed: %s" % e)
        return None


def main():
    try:
        with open("data/data.js", encoding="utf-8") as f:
            want = stamp_of(f.read())
    except OSError as e:
        print("cannot read data/data.js: %s" % e)
        return 0
    if not want:
        print("no stamp in data/data.js, nothing to wait for")
        return 0
    print("stamp in the tree: %s" % want)
    deadline = time.time() + LIMIT_SECONDS
    while True:
        live = live_stamp()
        if live:
            print("live stamp: %s" % live)
            # Stamps are fixed width ("2026-12-13 08:06 UTC"), so plain string
            # comparison orders them. A newer live stamp also counts as caught up.
            if live >= want:
                print("live site is caught up")
                return 0
        if time.time() > deadline:
            print("::warning::live site still behind after %d minutes, auditing anyway" % (LIMIT_SECONDS // 60))
            return 0
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    sys.exit(main())
