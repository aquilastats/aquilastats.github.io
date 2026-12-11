#!/usr/bin/env python3
"""Join the hand-written stylesheets into one file and shrink it.

The five (now six) sheets are the source of truth and stay in css/. This writes
css/site.css in the order the pages used to load them, so the cascade does not
change, then removes comments and redundant whitespace.

Run:  python3 tools/bundle_css.py
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDER = ["style.css", "v3.css", "light.css", "fm.css", "pagehead.css", "a11y.css"]
OUT = os.path.join(ROOT, "css", "site.css")

def minify(css):
    # comments
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    # collapse whitespace
    css = re.sub(r"\s+", " ", css)
    # space around structural characters only; calc() keeps its operators spaced
    css = re.sub(r"\s*([{};,])\s*", r"\1", css)
    css = re.sub(r"\s*:\s*", ":", css)
    css = re.sub(r";}", "}", css)
    # a space is still needed between a selector and the next one after a brace
    css = re.sub(r"}\s*", "}", css)
    return css.strip()

def main():
    parts = []
    for name in ORDER:
        path = os.path.join(ROOT, "css", name)
        if not os.path.exists(path):
            print("missing", path)
            return 1
        with open(path, encoding="utf-8") as f:
            body = f.read()
        # keep the url() paths, they are relative to css/ in every sheet
        parts.append("/* %s */\n" % name + body)
    raw = "\n".join(parts)
    out = minify(raw)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(out)
    print("css/site.css  %d KB -> %d KB" % (len(raw) / 1024, len(out) / 1024))
    return 0

if __name__ == "__main__":
    sys.exit(main())
