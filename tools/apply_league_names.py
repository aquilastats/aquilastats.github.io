#!/usr/bin/env python3
"""Push the catalog's competition names into the published data files.

The catalog is the source of truth for a competition's name in either language,
so a name fixed there should not have to wait for a network bake to appear.
"""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cat = {c["code"]: c for c in json.load(open(os.path.join(ROOT, "tools", "leagues_catalog.json"), encoding="utf-8"))}

changed = 0
for path in sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.js"))):
    base = os.path.basename(path)
    if base in ("index.js", "today.js") or base.endswith((".sq.js", ".md.js")):
        continue
    code = base[:-3]
    cfg = cat.get(code)
    if not cfg:
        continue
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"(.*?=)(\{.*\});\s*$", raw, re.S)
    if not m:
        continue
    try:
        d = json.loads(m.group(2))
    except ValueError:
        continue
    if d.get("ar") == cfg.get("ar") and d.get("country") == cfg.get("country"):
        continue
    if cfg.get("ar"):
        d["ar"] = cfg["ar"]
    else:
        d.pop("ar", None)
    if cfg.get("country"):
        d["country"] = cfg["country"]
    open(path, "w", encoding="utf-8").write(m.group(1) + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
    changed += 1

# the index carries the names the rail and the search use
ipath = os.path.join(ROOT, "data", "leagues", "index.js")
raw = open(ipath, encoding="utf-8").read()
m = re.match(r"(.*?=)(\[.*\]);\s*$", raw, re.S)
if m:
    rows = json.loads(m.group(2))
    n = 0
    for r in rows:
        cfg = cat.get(r.get("code"))
        if cfg and (r.get("ar") != cfg.get("ar") or r.get("country") != cfg.get("country")):
            if cfg.get("ar"):
                r["ar"] = cfg["ar"]
            else:
                r.pop("ar", None)
            if cfg.get("country"):
                r["country"] = cfg["country"]
            n += 1
    if n:
        open(ipath, "w", encoding="utf-8").write(m.group(1) + json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + ";\n")
        changed += 1
        print("index: %d names updated" % n)

print("competition files updated:", changed)

# The board keeps its own copy of the league list, so it needs the same names.
tpath = os.path.join(ROOT, "data", "leagues", "today.js")
raw = open(tpath, encoding="utf-8").read()
m = re.match(r"(.*?=)(\{.*\});\s*$", raw, re.S)
if m:
    d = json.loads(m.group(2))
    n = 0
    for row in d.get("leagues") or []:
        cfg = cat.get(row.get("code"))
        if cfg and cfg.get("ar") and row.get("ar") != cfg["ar"]:
            row["ar"] = cfg["ar"]
            n += 1
    if n:
        open(tpath, "w", encoding="utf-8").write(m.group(1) + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
        print("today.js: %d competition names updated" % n)
