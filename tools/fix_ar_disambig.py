#!/usr/bin/env python3
"""Reject Arabic names that are really Wikipedia disambiguation pages.

Arabic Wikipedia marks a disambiguation page with a suffix, so a resolver that
matched the wrong page hands back "Name (disambiguation)" as if it were the
player's name. That must never render: the name is dropped and the feed's Latin
name stands, which is also the honest answer when two players share a name.

Scrubs the published data, the squad and match files, and the resolver cache, so
a rejected title cannot come back on the next bake.
"""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKERS = ("توضيح", "(disambiguation)")

def bad(v):
    return isinstance(v, str) and any(m in v for m in MARKERS)

def scrub(node, removed):
    if isinstance(node, dict):
        for k in list(node.keys()):
            v = node[k]
            if k in ("ar", "ar_name") and bad(v):
                del node[k]
                removed.append(v)
                continue
            scrub(v, removed)
    elif isinstance(node, list):
        for v in node:
            scrub(v, removed)

removed = []
files = 0
for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.js"))):
    if os.path.basename(path) in ("index.js", "today.js"):
        continue
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"(.*?=)(\{.*\});\s*$", raw, re.S)
    if not m:
        continue
    try:
        d = json.loads(m.group(2))
    except ValueError:
        continue
    before = len(removed)
    scrub(d, removed)
    if len(removed) > before:
        open(path, "w", encoding="utf-8").write(
            m.group(1) + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
        files += 1

# the resolver cache: a rejected title must not be served again
cache_path = os.path.join(ROOT, "tools", "ar_names_cache.json")
cache_dropped = 0
try:
    cache = json.load(open(cache_path, encoding="utf-8"))
    for k in list(cache.keys()):
        if bad(cache[k]) if isinstance(cache[k], str) else False:
            del cache[k]
            cache_dropped += 1
    if cache_dropped:
        json.dump(cache, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False)
except Exception:
    pass

print("rejected %d Arabic names in %d files; %d cache entries dropped" % (len(removed), files, cache_dropped))
for v in removed[:10]:
    print("  rejected:", v)
