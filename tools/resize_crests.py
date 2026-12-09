#!/usr/bin/env python3
"""Keep crest files at the size they are drawn.

Crests are shown at 22 to 64 CSS pixels, so anything past 128 is bytes nobody
sees. The feed serves them at 500, which put 66 MB of crests on the site.
"""
import os
from PIL import Image

SRC = "img/crests"
MAX = 128
before = after = 0
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".png"):
        continue
    path = os.path.join(SRC, name)
    before += os.path.getsize(path)
    im = Image.open(path).convert("RGBA")
    if max(im.size) > MAX:
        im.thumbnail((MAX, MAX), Image.LANCZOS)
        im.save(path, optimize=True)
    after += os.path.getsize(path)
print("crests: %.1f MB -> %.1f MB across %d files"
      % (before / 1e6, after / 1e6, len([n for n in os.listdir(SRC) if n.endswith(".png")])))
