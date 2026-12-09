#!/usr/bin/env python3
"""Download club badges and player photos into img/badges and img/players (build time, not hotlinked).
Codes come from the FPL bootstrap-static data in data/data.js (team code, player photo code).
Photos are saved as 250x250 WebP (quality 88) (the source file for that path is 500x500, so it is downscaled to keep the repo small).
Needs: pip install pillow"""
import json, os, io, sys, urllib.request, concurrent.futures as cf
from PIL import Image
root=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..")
d=json.loads(open(os.path.join(root,"data","data.js"),encoding="utf-8").read().split("=",1)[1].rstrip().rstrip(";"))
B="https://resources.premierleague.com/premierleague/"
def get(u):
    r=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(r,timeout=30) as x: return x.read()
def valid(b):
    try:
        im=Image.open(io.BytesIO(b));im.verify();return True
    except Exception: return False
def badge(t):
    out=os.path.join(root,"img","badges",f"{t['code']}.png")
    if os.path.exists(out): return t["s"],"cached"
    for u in (B+f"badges/t{t['code']}.png",B+f"badges/70/t{t['code']}.png"):
        try:
            b=get(u)
            if valid(b): open(out,"wb").write(b);return t["s"],"ok"
        except Exception: pass
    return t["s"],"MISSING"
def photo(p):
    out=os.path.join(root,"img","players",f"{p['photo']}.webp")
    if os.path.exists(out): return p["photo"],"cached"
    try:
        b=get(B+f"photos/players/250x250/p{p['photo']}.png")
        if not valid(b): return p["photo"],"MISSING"
        im=Image.open(io.BytesIO(b)).convert("RGBA")
        if im.size!=(250,250): im=im.resize((250,250),Image.LANCZOS)
        im.save(out,"WEBP",quality=88,method=6,alpha_quality=95);return p["photo"],"ok"
    except Exception: pass
    try:  # fallback: current-season portrait (220x280): crop the top square (head and shoulders), no stretching
        b=get(B.replace("premierleague/","premierleague25/")+f"photos/players/110x140/{p['photo']}.png")
        if not valid(b): return p["photo"],"MISSING"
        im=Image.open(io.BytesIO(b)).convert("RGBA");w,h=im.size
        im=im.crop((0,0,w,w)).resize((250,250),Image.LANCZOS);im.save(out,"WEBP",quality=88,method=6,alpha_quality=95);return p["photo"],"fallback"
    except Exception: return p["photo"],"MISSING"
with cf.ThreadPoolExecutor(8) as ex:
    bt=list(ex.map(badge,d["teams"]));pt=list(ex.map(photo,d["players"]))
from collections import Counter;print(Counter(s for a,s in pt))
mb=[a for a,s in bt if s=="MISSING"];mp=sorted({a for a,s in pt if s=="MISSING"})
import numpy as np
def is_white(c):
    a=np.asarray(Image.open(os.path.join(root,"img","badges",f"{c}.png")).convert("RGBA"));m=a[...,3]>200
    return bool(m.any() and a[m][:,:3].mean()>235)
json.dump({"white":[t["code"] for t in d["teams"] if os.path.exists(os.path.join(root,"img","badges",f"{t['code']}.png")) and is_white(t["code"])],"badges":[t["code"] for t in d["teams"] if os.path.exists(os.path.join(root,"img","badges",f"{t['code']}.png"))],
 "photos":[p["photo"] for p in d["players"] if os.path.exists(os.path.join(root,"img","players",f"{p['photo']}.webp"))]},
 open(os.path.join(root,"data","images.tmp"),"w"),separators=(",",":"))
j=open(os.path.join(root,"data","images.tmp")).read();os.remove(os.path.join(root,"data","images.tmp"))
open(os.path.join(root,"data","images.js"),"w").write("window.AQ_IMG="+j+";\n")
print("badges missing:",mb);print("photos missing:",len(mp),mp[:10])
