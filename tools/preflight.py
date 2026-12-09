#!/usr/bin/env python3
"""Parse everything before it is pushed.

A syntax error in one script publishes fine and breaks the page silently, so
this runs over every script in the tree, not just the ones that changed:
every .js file, every inline <script> in every page, and every Python tool.
"""
import ast, glob, os, re, subprocess, sys, tempfile

bad = []

def node_check(path):
    r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
    if r.returncode != 0:
        line = (r.stderr or "").strip().splitlines()
        bad.append((path, line[-1] if line else "does not parse"))

scripts = sorted(glob.glob("js/*.js") + glob.glob("*.js") + glob.glob("tools/*.mjs"))
for s in scripts:
    node_check(s)

INLINE = re.compile(r"<script(?![^>]*type=\"application/ld\+json\")(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)
for page in sorted(glob.glob("*.html")):
    body = open(page, encoding="utf-8").read()
    for i, block in enumerate(INLINE.findall(body)):
        code = block.strip()
        if not code:
            continue
        fd, tmp = tempfile.mkstemp(suffix=".js")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(code)
        r = subprocess.run(["node", "--check", tmp], capture_output=True, text=True)
        if r.returncode != 0:
            line = (r.stderr or "").strip().splitlines()
            bad.append(("%s inline script %d" % (page, i + 1), line[-1] if line else "does not parse"))
        os.unlink(tmp)

for py in sorted(glob.glob("tools/*.py")):
    try:
        ast.parse(open(py, encoding="utf-8").read(), py)
    except SyntaxError as e:
        bad.append((py, "line %s: %s" % (e.lineno, e.msg)))

print("%d scripts, %d pages, %d tools checked" % (len(scripts), len(glob.glob("*.html")), len(glob.glob("tools/*.py"))))
for path, why in bad:
    print("FAIL %s: %s" % (path, why))
if bad:
    print("\nPREFLIGHT FAILED: %d file(s) do not parse" % len(bad))
    sys.exit(1)
print("preflight ok")
