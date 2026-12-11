#!/usr/bin/env python3
"""Write a real HTML page for every competition and every club.

The site's league and club pages are query strings filled in by JavaScript, so a
search engine sees an empty page. This script writes the same information into
static files that work with JavaScript switched off:

    league/<code>/index.html      table, last results, next fixtures
    club/<code>/<slug>/index.html position, last results, next fixtures, squad

It also writes sitemap.xml and robots.txt. Standard library only.

Run:  python3 tools/build_static.py            (all competitions)
      python3 tools/build_static.py --only eng.1 --limit 2   (a quick look)
"""
import argparse, html, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://aquilastats.github.io/"
SITE = "Aquila Stats"
E = lambda s: html.escape(str(s), quote=True)

def read_js(path, marker):
    """Pull the JSON object out of a `window.X=...` data file."""
    with open(path, encoding="utf-8") as f:
        s = f.read()
    i = s.find(marker)
    if i < 0:
        return None
    body = s[i + len(marker):].strip().rstrip(";")
    return json.loads(body)

def load_index():
    with open(os.path.join(ROOT, "data/leagues/index.js"), encoding="utf-8") as f:
        s = f.read()
    i = s.find("window.AQ_LEAGUE_INDEX=")
    return json.loads(s[i + len("window.AQ_LEAGUE_INDEX="):].strip().rstrip(";"))

def load_league(code):
    p = os.path.join(ROOT, "data/leagues/%s.js" % code)
    if not os.path.exists(p):
        return None
    return read_js(p, 'AQ_LEAGUES["%s"]=' % code)

def load_squad(code):
    p = os.path.join(ROOT, "data/leagues/%s.sq.js" % code)
    if not os.path.exists(p):
        return {}
    return read_js(p, 'AQ_SQUADS["%s"]=' % code) or {}

ARABIC = re.compile(r"[\u0600-\u06FF]")
def slugify(name, fallback):
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    if not s:
        s = "club-" + str(fallback)
    return s[:60]

def dt(iso):
    return (iso or "").replace("T", " ").replace("Z", "").strip()

def fmt_date(iso):
    d = dt(iso)
    return d[:10] if d else ""

def fmt_time(iso):
    d = dt(iso)
    return d[11:16] if len(d) > 11 else ""

HEAD = """<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{base}img/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="{site}">
<meta name="theme-color" content="#0B1F3A">
<link rel="preload" href="{up}fonts/roboto-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{up}fonts/noto-ar-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}css/site.css?v={ver}">
<link rel="icon" href="{up}img/favicon.png">
<link rel="apple-touch-icon" href="{up}img/apple-touch-icon.png">
<link rel="manifest" href="{up}manifest.webmanifest">
<script type="application/ld+json">{jsonld}</script>
</head>
<body>
<header class="top"><div class="in">
<a class="brand" href="{up}index.html" aria-label="Aquila Stats"><img src="{up}img/wordmark-cream.png" alt="Aquila" class="wm"></a>
<nav class="main" style="display:flex;gap:6px;margin-inline-start:auto;flex-wrap:wrap"><a style="color:#F4F1EA;text-decoration:none;font-size:14px;padding:8px 12px" href="{up}index.html">الرئيسية</a><a style="color:#F4F1EA;text-decoration:none;font-size:14px;padding:8px 12px" href="{up}leagues.html">البطولات</a><a style="color:#F4F1EA;text-decoration:none;font-size:14px;padding:8px 12px" href="{up}favourites.html">المفضلة</a></nav>
</div></header>
<main id="m">
"""

TAIL = """</main>
<footer><p>أكويلا ستاتس · البيانات من مصادر عامة مجانية، وليست تابعة لأي بطولة أو نادٍ. آخر تحديث: {updated}.</p></footer>
</body>
</html>
"""

def page(path, title, desc, url, up, ver, jsonld, body, updated):
    out = HEAD.format(title=E(title), desc=E(desc), url=E(url), up=up, ver=ver,
                      jsonld=json.dumps(jsonld, ensure_ascii=False), site=E(SITE), base=BASE)
    out += body + TAIL.format(updated=E(updated))
    write_if_changed(path, out)

def write_if_changed(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return True

def table_html(rows, teams):
    if not rows:
        return ""
    out = ['<table><thead><tr><th>#</th><th>الفريق</th><th>لعب</th><th>الفارق</th><th>نقاط</th></tr></thead><tbody>']
    for r in rows:
        t = teams.get(str(r.get("t"))) or {}
        nm = (t.get("ar") or r.get("n") or "")
        out.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
            E(r.get("r", "")), E(nm), E(r.get("p", "")),
            '<span dir="ltr">%s</span>' % E(("%+d" % r["gd"]) if isinstance(r.get("gd"), int) else r.get("gd", "")), E(r.get("pts", ""))))
    out.append("</tbody></table>")
    return "".join(out)

def fixtures_html(fixtures, teams, finished, limit=6):
    picked = [f for f in fixtures if (f.get("st") == "ft") == finished]
    picked.sort(key=lambda f: f.get("d") or "", reverse=finished)
    picked = picked[:limit]
    if not picked:
        return "<p>لا توجد مباريات.</p>"
    out = ["<ul>"]
    for f in picked:
        h = (teams.get(str(f.get("h"))) or {}).get("ar") or ""
        a = (teams.get(str(f.get("a"))) or {}).get("ar") or ""
        if finished:
            line = "%s %s - %s %s" % (h, f.get("hs", ""), f.get("as", ""), a)
        else:
            line = "%s - %s · %s %s" % (h, a, fmt_date(f.get("d")), fmt_time(f.get("d")))
        out.append("<li>%s</li>" % E(line))
    out.append("</ul>")
    return "".join(out)

def build(only=None, limit=None, ver="1"):
    idx = load_index()
    if only:
        idx = [l for l in idx if l["code"] == only]
    urls = []
    written = 0
    for i, meta in enumerate(idx):
        code = meta["code"]
        L = load_league(code)
        if not L:
            continue
        teams = L.get("teams") or {}
        updated = L.get("updated") or ""
        lname = L.get("ar") or meta.get("ar") or L.get("name") or code
        len_name = L.get("name") or meta.get("name") or code
        season = L.get("season") or meta.get("season") or ""
        lurl = BASE + "league/%s/" % code
        lpath = os.path.join(ROOT, "league", code, "index.html")

        rows = ((L.get("tables") or [{}])[0] or {}).get("rows") or []
        fixtures = L.get("fixtures") or []
        body = ['<h1>%s</h1>' % E(lname), '<p class="sub">%s · %s</p>' % (E(len_name), E(season))]
        body.append("<h2>الترتيب</h2>" + (table_html(rows, teams) or "<p>لا يوجد جدول.</p>"))
        body.append("<h2>آخر النتائج</h2>" + fixtures_html(fixtures, teams, True))
        body.append("<h2>المباريات القادمة</h2>" + fixtures_html(fixtures, teams, False))

        # club links, with their own pages
        slugs = {}
        used = set()
        for tid, t in teams.items():
            sl = slugify(t.get("n"), tid)
            if sl in used:
                sl = "%s-%s" % (sl, tid)
            used.add(sl)
            slugs[tid] = sl
        if teams:
            body.append("<h2>الأندية</h2><ul>")
            for tid, t in teams.items():
                body.append('<li><a href="%sclub/%s/%s/">%s</a></li>' % (
                    BASE, code, slugs[tid], E(t.get("ar") or t.get("n") or tid)))
            body.append("</ul>")

        jsonld = {
            "@context": "https://schema.org",
            "@type": "SportsOrganization",
            "name": len_name,
            "alternateName": lname,
            "url": lurl,
            "sport": "Football",
        }
        desc = "جدول %s %s، آخر النتائج والمباريات القادمة مع ترتيب الفرق ونقاطها." % (lname, season)
        page(lpath, "%s · %s" % (lname, SITE), desc, lurl, "../../", ver, jsonld, "".join(body), updated)
        urls.append((lurl, updated))
        written += 1

        # club pages
        squad = load_squad(code)
        for tid, t in teams.items():
            sl = slugs[tid]
            cname = t.get("ar") or t.get("n") or tid
            en = t.get("n") or cname
            curl_ = BASE + "club/%s/%s/" % (code, sl)
            cpath = os.path.join(ROOT, "club", code, sl, "index.html")
            row = next((r for r in rows if str(r.get("t")) == str(tid)), None)
            b = ['<h1>%s</h1>' % E(cname), '<p class="sub">%s · %s</p>' % (E(en), E(lname))]
            if row:
                b.append('<p>المركز %s · %s نقطة من %s مباراة · فارق الأهداف %s</p>' % (
                    E(row.get("r")), E(row.get("pts")), E(row.get("p")),
                    E(("%+d" % row["gd"]) if isinstance(row.get("gd"), int) else row.get("gd", ""))))
            mine = [f for f in fixtures if str(f.get("h")) == str(tid) or str(f.get("a")) == str(tid)]
            b.append("<h2>آخر النتائج</h2>" + fixtures_html(mine, teams, True))
            b.append("<h2>المباريات القادمة</h2>" + fixtures_html(mine, teams, False))
            sq = (squad or {}).get(str(tid)) or {}
            players = sq.get("players") or []
            if players:
                b.append("<h2>الفريق</h2><ul>")
                for p in players[:40]:
                    b.append("<li>%s</li>" % E(p.get("n") or ""))
                b.append("</ul>")
            b.append('<p><a href="%sleague/%s/">جدول %s</a> · <a href="%sclub.html?c=%s&amp;t=%s">الصفحة التفاعلية</a></p>' % (
                BASE, code, E(lname), BASE, E(code), E(tid)))
            cjson = {
                "@context": "https://schema.org",
                "@type": "SportsTeam",
                "name": en,
                "alternateName": cname,
                "sport": "Football",
                "url": curl_,
                "memberOf": {"@type": "SportsOrganization", "name": len_name, "url": lurl},
            }
            cdesc = "%s في %s %s: المركز، آخر النتائج، المباريات القادمة والفريق." % (cname, lname, season)
            page(cpath, "%s · %s" % (cname, SITE), cdesc, curl_, "../../../", ver, cjson, "".join(b), updated)
            urls.append((curl_, updated))
            written += 1

        if limit and written >= limit:
            break

    return urls, written

def write_sitemap(urls, updated):
    core = ["", "matches.html", "leagues.html", "table.html", "egypt.html", "favourites.html",
            "quiz.html", "about.html", "privacy.html"]
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in core:
        lines.append("<url><loc>%s%s</loc></url>" % (BASE, u))
    for u, ts in sorted(set(urls)):
        lm = "<lastmod>%s</lastmod>" % ts.replace(" ", "T").replace("UTC", "Z") if ts else ""
        lines.append("<url><loc>%s</loc>%s</url>" % (E(u), lm))
    lines.append("</urlset>")
    write_if_changed(os.path.join(ROOT, "sitemap.xml"), "\n".join(lines) + "\n")
    write_if_changed(os.path.join(ROOT, "robots.txt"),
                     "User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % BASE)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    ver = "1"
    sw = os.path.join(ROOT, "sw.js")
    if os.path.exists(sw):
        m = re.search(r'const V = "aq-([0-9a-f]+)"', open(sw, encoding="utf-8").read())
        if m:
            ver = m.group(1)
    urls, n = build(a.only, a.limit, ver)
    if not a.only:
        write_sitemap(urls, "")
    print("static pages written:", n, "| sitemap urls:", len(urls))

if __name__ == "__main__":
    main()
