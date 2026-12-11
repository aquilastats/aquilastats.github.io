#!/usr/bin/env python3
"""Stamp the cache version from the files themselves.

The service worker used to carry a hand-written version ("aq-v129") and the
stylesheets a hand-written ?v=65. Both are now derived from the content, so a
deploy can never leave a phone on an old copy of the site.

Run it after the bake and before the commit:  python3 tools/stamp_version.py
"""
import hashlib, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SW = os.path.join(ROOT, "sw.js")

def collect():
    out = []
    for d, _, names in os.walk(ROOT):
        if "/." in d or "/tools" in d or "/img" in d or "/fonts" in d or "/proxy" in d:
            continue
        for n in sorted(names):
            if n.endswith((".html", ".css", ".js", ".webmanifest")):
                out.append(os.path.join(d, n))
    return out

def main():
    h = hashlib.sha1()
    files = [p for p in collect() if os.path.abspath(p) != os.path.abspath(SW)]
    for p in sorted(files):
        rel = os.path.relpath(p, ROOT)
        h.update(rel.encode())
        with open(p, "rb") as f:
            h.update(f.read())
    tag = h.hexdigest()[:8]

    with open(SW, encoding="utf-8") as f:
        sw = f.read()
    sw2 = re.sub(r'const V = "aq-[^"]*"', 'const V = "aq-%s"' % tag, sw, count=1)
    if sw2 != sw:
        with open(SW, "w", encoding="utf-8") as f:
            f.write(sw2)

    changed = 0
    for name in os.listdir(ROOT):
        if not name.endswith(".html"):
            continue
        p = os.path.join(ROOT, name)
        with open(p, encoding="utf-8") as f:
            s = f.read()
        s2 = re.sub(r'(href="css/site\.css)\?v=[^"]*"', r'\1?v=%s"' % tag, s)
        if s2 != s:
            with open(p, "w", encoding="utf-8") as f:
                f.write(s2)
            changed += 1
    print("version aq-%s  (%d pages restamped)" % (tag, changed))
    return 0

if __name__ == "__main__":
    sys.exit(main())
