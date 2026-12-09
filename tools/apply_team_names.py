#!/usr/bin/env python3
"""Write the hand-written club names into the published league files.

tools/team_names.json is the one source of truth for a club's Arabic name, keyed
by the feed's team id, the same way tools/leagues_catalog.json owns competition
names. Re-running a bake does not lose these, because the bake writes the field
from the feed and this step runs after it.
"""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = json.load(open(os.path.join(ROOT, "tools", "team_names.json"), encoding="utf-8"))


def entries(ts):
    if isinstance(ts, dict):
        return [(k, v) for k, v in ts.items() if isinstance(v, dict)]
    return [(t.get("id") or t.get("t"), t) for t in ts if isinstance(t, dict)]


changed = files = 0
for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.js"))):
    base = os.path.basename(path)
    if base in ("index.js", "today.js") or base.endswith((".sq.js", ".md.js")):
        continue
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"(.*?=)(\{.*\});\s*$", raw, re.S)
    if not m:
        continue
    try:
        d = json.loads(m.group(2))
    except ValueError:
        continue
    touched = 0
    for tid, t in entries(d.get("teams") or []):
        ar = NAMES.get(str(tid))
        if ar and t.get("ar") != ar:
            t["ar"] = ar
            touched += 1
    if touched:
        open(path, "w", encoding="utf-8").write(m.group(1) + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
        changed += touched
        files += 1
print("club names written: %d in %d files" % (changed, files))

# The board's own copy of the team map needs the names too, or the board keeps
# showing Latin names for clubs the league files already have in Arabic.
tpath = os.path.join(ROOT, "data", "leagues", "today.js")
raw = open(tpath, encoding="utf-8").read()
m2 = re.match(r"(.*?=)(\{.*\});\s*$", raw, re.S)
if m2:
    d = json.loads(m2.group(2))
    n = 0
    for tid, t in (d.get("teams") or {}).items():
        ar = NAMES.get(str(tid))
        if ar and isinstance(t, dict) and t.get("ar") != ar:
            t["ar"] = ar
            n += 1
    if n:
        open(tpath, "w", encoding="utf-8").write(m2.group(1) + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
        print("today.js: %d club names written" % n)
