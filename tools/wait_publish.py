#!/usr/bin/env python3
"""Wait until the live site is serving the bake stamp that is in the tree.

The audit job used to sleep a fixed 90 seconds and then judge the live site.
Pages often needs longer than that, so the audit failed on a site that was
perfectly fine and only a few minutes behind. This waits for the stamp the
bake wrote into data/data.js to appear on the live site and never fails the
job itself: the audit that follows still decides.

The wait backs off instead of polling at a fixed rate, because a Pages deploy
that is a few minutes slow should not cost the same as one that is seconds
slow. When the window runs out the message says plainly that the check gave
up, so a timeout is never mistaken for a fault on the site.
"""
import re, sys, time, urllib.request

BASE = "https://aquilastats.github.io/"
FIRST_POLL = 10          # seconds before the first retry
BACKOFF = 1.6            # each retry waits this much longer than the last
MAX_POLL = 90            # never wait longer than this between retries
WINDOW_SECONDS = 900     # fifteen minutes in total
STAMP = re.compile(r'"updated":"([^"]+)"')


def stamp_of(text):
    m = STAMP.search(text)
    return m.group(1) if m else None


def live_stamp():
    url = "%sdata/data.js?x=%d" % (BASE, int(time.time() * 1000))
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
    started = time.time()
    deadline = started + WINDOW_SECONDS
    wait = FIRST_POLL
    attempt = 0

    while True:
        attempt += 1
        live = live_stamp()
        if live:
            print("attempt %d at %ds: live stamp %s" % (attempt, int(time.time() - started), live))
            # Stamps are fixed width ("2026-12-13 08:06 UTC"), so plain string
            # comparison orders them. A newer live stamp also counts as caught up.
            if live >= want:
                print("live site is caught up after %ds" % int(time.time() - started))
                return 0
        if time.time() + wait > deadline:
            print("::warning::the publish check timed out after %d minutes. This is the check "
                  "giving up waiting for the Pages deploy, not a fault on the site: the audit "
                  "below still judges whatever the live site is actually serving."
                  % (WINDOW_SECONDS // 60))
            return 0
        time.sleep(wait)
        wait = min(MAX_POLL, int(wait * BACKOFF))


if __name__ == "__main__":
    sys.exit(main())
