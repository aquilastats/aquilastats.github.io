#!/usr/bin/env python3
"""Bake league snapshots for the Aquila site from ESPN's public JSON endpoints.

Six competitions, no key, no signup. Writes one JS file per league into data/leagues/
plus an index, and downloads club crests and league marks into img/ once.

  python3 tools/bake_leagues.py --mode=full   # fixtures, results, table, scorers
  python3 tools/bake_leagues.py --mode=live   # this month's scores + table, merged in
  python3 tools/bake_leagues.py --only=esp.1  # a single competition

Files are written only when their content changes, so the scheduled job stays quiet
when nothing moved.
"""
import argparse, datetime, json, os, re, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "leagues")
CRESTS = os.path.join(ROOT, "img", "crests")
LOGOS = os.path.join(ROOT, "img", "leagues")
UA = "aquila-site-bake/1.0 (+static site snapshot)"

CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "leagues_catalog.json")


def load_catalog(base):
    """Every competition the feed actually serves, with country and tier.

    The curated entries keep their Arabic names; the rest carry what the feed
    calls them until a hand-written Arabic name is added.
    """
    by_code = {c["code"]: c for c in base}
    rows = json.load(open(CATALOG, encoding="utf-8"))
    out = []
    for row in rows:
        entry = dict(row)
        if row["code"] in by_code:
            merged = dict(by_code[row["code"]])
            merged.update({k: v for k, v in entry.items() if k not in merged})
            entry = merged
        out.append(entry)
    return out


LEAGUES = [
    {"code": "esp.1", "name": "La Liga", "ar": "الدوري الإسباني"},
    {"code": "ita.1", "name": "Serie A", "ar": "الدوري الإيطالي"},
    {"code": "ger.1", "name": "Bundesliga", "ar": "الدوري الألماني"},
    {"code": "uefa.champions", "name": "Champions League", "ar": "دوري أبطال أوروبا"},
    {"code": "ksa.1", "name": "Saudi Pro League", "ar": "دوري روشن السعودي"},
    {"code": "caf.champions", "name": "CAF Champions League", "ar": "دوري أبطال أفريقيا"},
    {"code": "caf.confed", "name": "CAF Confederation Cup", "ar": "كأس الكونفدرالية الأفريقية"},
]
LEAGUES = load_catalog(LEAGUES)  # every competition with a real table and real fixtures

# Curated Arabic club names. Clubs not listed keep their Latin name on the Arabic page,
# the way Arabic stat sites print foreign player names.
AR_CLUBS = {
    # Spain
    "Barcelona": "برشلونة", "Real Madrid": "ريال مدريد", "Atlético Madrid": "أتلتيكو مدريد",
    "Athletic Club": "أتلتيك بلباو", "Real Sociedad": "ريال سوسييداد", "Villarreal": "فياريال",
    "Real Betis": "ريال بيتيس", "Sevilla": "إشبيلية", "Valencia": "فالنسيا", "Celta Vigo": "سيلتا فيغو",
    "Getafe": "خيتافي", "Osasuna": "أوساسونا", "Mallorca": "مايوركا", "Rayo Vallecano": "رايو فاييكانو",
    "Espanyol": "إسبانيول", "Alavés": "ألافيس", "Elche": "إلتشي", "Levante": "ليفانتي",
    "Girona": "جيرونا", "Real Oviedo": "ريال أوفييدو", "Deportivo": "ديبورتيفو لا كورونيا",
    "Málaga": "ملقة", "Racing Santander": "راسينغ سانتاندير", "Real Valladolid": "بلد الوليد",
    "Las Palmas": "لاس بالماس", "Cádiz": "قادش", "Almería": "ألميريا", "Granada": "غرناطة",
    # Italy
    "Inter Milan": "إنتر ميلان", "AC Milan": "ميلان", "Juventus": "يوفنتوس", "Napoli": "نابولي",
    "AS Roma": "روما", "Lazio": "لاتسيو", "Atalanta": "أتالانتا", "Fiorentina": "فيورنتينا",
    "Bologna": "بولونيا", "Torino": "تورينو", "Udinese": "أودينيزي", "Genoa": "جنوى",
    "Cagliari": "كالياري", "Como": "كومو", "Lecce": "ليتشي", "Hellas Verona": "هيلاس فيرونا",
    "Parma": "بارما", "Sassuolo": "ساسولو", "Pisa": "بيزا", "Cremonese": "كريمونيزي",
    "Frosinone": "فروزينوني", "Empoli": "إمبولي", "Venezia": "فينيزيا", "Monza": "مونزا",
    # Germany
    "Bayern Munich": "بايرن ميونخ", "Borussia Dortmund": "بوروسيا دورتموند", "RB Leipzig": "لايبزيغ",
    "Bayer Leverkusen": "باير ليفركوزن", "Eintracht Frankfurt": "آينتراخت فرانكفورت",
    "VfB Stuttgart": "شتوتغارت", "SC Freiburg": "فرايبورغ", "Freiburg": "فرايبورغ",
    "VfL Wolfsburg": "فولفسبورغ", "Wolfsburg": "فولفسبورغ", "Mainz": "ماينز",
    "Werder Bremen": "فيردر بريمن", "Hoffenheim": "هوفنهايم", "Augsburg": "أوغسبورغ",
    "Union Berlin": "يونيون برلين", "Borussia Mönchengladbach": "بوروسيا مونشنغلادباخ",
    "FC Cologne": "كولن", "Cologne": "كولن", "Hamburger SV": "هامبورغ", "Hamburg SV": "هامبورغ",
    "St. Pauli": "سانت باولي", "Heidenheim": "هايدنهايم", "Schalke 04": "شالكه",
    "Hertha Berlin": "هرتا برلين", "Holstein Kiel": "هولشتاين كيل", "VfL Bochum": "بوخوم", "Bochum": "بوخوم",
    # Saudi Arabia
    "Al Hilal": "الهلال", "Al Nassr": "النصر", "Al Ittihad": "الاتحاد", "Al Ahli": "الأهلي",
    "Al Shabab": "الشباب", "Al Ettifaq": "الاتفاق", "Al Taawoun": "التعاون", "Al Fateh": "الفتح",
    "Al Khaleej": "الخليج", "Al Fayha": "الفيحاء", "Al Riyadh": "الرياض", "Al Raed": "الرائد",
    "Al Okhdood": "الأخدود", "Damac": "ضمك", "Abha": "أبها", "Al Wehda": "الوحدة",
    "Al Hazem": "الحزم", "Al Qadsiah": "القادسية", "Al Kholood": "الخلود", "Neom": "نيوم",
    "Al Najma": "النجمة", "Al Orobah": "العروبة", "Al Ta'ee": "الطائي",
    # Europe, Champions League regulars
    "Paris Saint-Germain": "باريس سان جيرمان", "Monaco": "موناكو", "Marseille": "مارسيليا",
    "Lille": "ليل", "Nice": "نيس", "Benfica": "بنفيكا", "Sporting CP": "سبورتنغ لشبونة",
    "Porto": "بورتو", "Ajax": "أياكس", "PSV Eindhoven": "آيندهوفن", "Feyenoord": "فينورد",
    "Club Brugge": "كلوب بروج", "Union Saint-Gilloise": "سان جيلواز", "Anderlecht": "أندرلخت",
    "Celtic": "سيلتيك", "Rangers": "رينجرز", "Galatasaray": "غلطة سراي", "Fenerbahçe": "فنربخشة",
    "Olympiacos": "أولمبياكوس", "Panathinaikos": "باناثينايكوس", "Slavia Prague": "سلافيا براغ",
    "Sparta Prague": "سبارتا براغ", "Viktoria Plzeň": "فيكتوريا بلزن", "Red Star Belgrade": "النجم الأحمر",
    "Dinamo Zagreb": "دينامو زغرب", "Shakhtar Donetsk": "شاختار دونيتسك", "Bodø/Glimt": "بودو غليمت",
    "Copenhagen": "كوبنهاغن", "Salzburg": "سالزبورغ", "Sturm Graz": "شتورم غراتس",
    "Young Boys": "يونغ بويز", "Basel": "بازل", "Qarabağ": "قره باغ", "Pafos": "بافوس",
    "Kairat Almaty": "كايرات", "Slovan Bratislava": "سلوفان براتيسلافا", "Malmö FF": "مالمو",
    "Ferencváros": "فيرينتسفاروش", "Lech Poznań": "لخ بوزنان", "Levski Sofia": "ليفسكي صوفيا",
    "Ludogorets Razgrad": "لودوغوريتس", "FCSB": "ستيوا بوخارست", "Viking FK": "فيكينغ",
    "Brann": "بران", "Union SG": "سان جيلواز", "Nice": "نيس",
    # Africa
    "Al Ahly": "الأهلي", "Zamalek": "الزمالك", "Pyramids": "بيراميدز", "Pyramids FC": "بيراميدز",
    "Esperance Sportive de Tunis": "الترجي التونسي", "Espérance de Tunis": "الترجي التونسي",
    "Raja Casablanca": "الرجاء", "Wydad Casablanca": "الوداد", "Mamelodi Sundowns": "صن داونز",
    "Orlando Pirates": "أورلاندو بيراتس", "Petro de Luanda": "بترو أتلتيكو", "Simba SC": "سيمبا",
    "Young Africans": "يانغ أفريكانز", "TP Mazembe": "مازيمبي", "ASEC Mimosas": "أسيك ميموزا",
    "Enyimba": "إنييمبا", "Al Merrikh": "المريخ", "Al Hilal Omdurman": "الهلال السوداني",
    "CR Belouizdad": "بلوزداد", "MC Alger": "مولودية الجزائر", "FAR Rabat": "الجيش الملكي",
    "Renaissance Berkane": "نهضة بركان", "USM Alger": "اتحاد الجزائر", "Djoliba": "جوليبا",
    "Maniema Union": "مانيما", "Sagrada Esperança": "ساغرادا", "Jwaneng Galaxy": "جوانينغ غالاكسي",
    "Mbabane Swallows": "مباباني", "Stade d'Abidjan": "ستاد أبيدجان", "Colombe Sportiv": "كولومب",
    "Colombe Sportive": "كولومب", "St Louis Suns": "سانت لويس", "Nsoatreman": "نسواتريمان",
    "Rivers United": "ريفرز يونايتد", "Al Masry": "المصري", "CS Sfaxien": "الصفاقسي",
    "Club Africain": "النادي الإفريقي", "Hearts of Oak": "هارتس أوف أوك", "Asante Kotoko": "أسانتي كوتوكو",
    # England and other regulars whose ESPN name differs from the Arabic article
    "Arsenal": "أرسنال", "Liverpool": "ليفربول", "Manchester City": "مانشستر سيتي",
    "Manchester United": "مانشستر يونايتد", "Aston Villa": "أستون فيلا", "Chelsea": "تشيلسي",
    "Tottenham Hotspur": "توتنهام هوتسبير", "Newcastle United": "نيوكاسل يونايتد",
    "Internazionale": "إنتر ميلان", "FC Porto": "بورتو", "Feyenoord Rotterdam": "فينورد",
    "Fenerbahce": "فنربخشة", "Bodo/Glimt": "بودو غليمت", "AEK Athens": "أيك أثينا",
    "TSG Hoffenheim": "هوفنهايم", "FC Augsburg": "أوغسبورغ", "SC Paderborn 07": "بادربورن",
    "SV Elversberg": "إلفرسبيرغ", "LASK Linz": "لينز", "Lens": "لنس",
    "1. FC Union Berlin": "يونيون برلين", "Neom SC": "نيوم", "Al Faisaly": "الفيصلي",
    "Al Diriyah": "الدرعية", "Al-Merrikh": "المريخ", "El Merriekh Bentiu": "المريخ بنتيو",
    "RSB Berkane": "نهضة بركان", "JS Saoura": "شبيبة الساورة", "Stade Malien": "ستاد ماليان",
    "Gor Mahia": "غور ماهيا", "Horoya": "هورويا", "FC Nouadhibou": "نواذيبو",
    "Vipers SC": "فايبرز", "Rivers United FC": "ريفرز يونايتد", "Medeama": "ميدياما",
    "Power Dynamos": "باور ديناموز", "San Pédro": "سان بيدرو", "Sabah FK": "صباح",
}

STATUS = {
    "STATUS_FULL_TIME": "ft", "STATUS_FINAL": "ft", "STATUS_FINAL_AET": "ft", "STATUS_FINAL_PEN": "ft",
    "STATUS_SCHEDULED": "ns", "STATUS_IN_PROGRESS": "live", "STATUS_HALFTIME": "live",
    "STATUS_END_PERIOD": "live", "STATUS_RAIN_DELAY": "live",
    "STATUS_POSTPONED": "pp", "STATUS_CANCELED": "pp", "STATUS_CANCELLED": "pp",
    "STATUS_ABANDONED": "pp", "STATUS_SUSPENDED": "pp", "STATUS_DELAYED": "pp",
}


def get(url, tries=4, timeout=45):
    req = urllib.request.Request(url, headers={"user-agent": UA, "accept": "application/json"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if i == tries - 1:
                raise
            # 403 and 429 from this API mean slow down, not a broken slug
            time.sleep(6 * (i + 1) if e.code in (403, 429) else 1.5 * (i + 1))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def get_bytes(url, tries=3, timeout=45):
    req = urllib.request.Request(url, headers={"user-agent": UA})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1:
                return None
            time.sleep(1.5 * (i + 1))


def num(v, default=0):
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return default


def score_of(c):
    s = c.get("score")
    if isinstance(s, dict):
        s = s.get("value")
    if s in (None, ""):
        return None
    try:
        return int(s)
    except (TypeError, ValueError):
        try:
            return int(float(s))
        except (TypeError, ValueError):
            return None


def logo_of(t):
    for l in t.get("logos") or []:
        href = l.get("href") or ""
        if "dark" not in href:
            return href
    return None


def team_bits(t):
    return {
        "id": str(t.get("id")),
        "n": t.get("displayName") or t.get("name") or "",
        "ab": t.get("abbreviation") or "",
        "logo": logo_of(t),
        "slug": t.get("slug") or "",
    }


def note_of(v):
    if isinstance(v, dict):
        v = v.get("description") or v.get("text") or v.get("shortText") or ""
    return (v or "").strip() or None


def fixture_from_event(e):
    comp = (e.get("competitions") or [{}])[0]
    st = ((comp.get("status") or {}).get("type") or {})
    kind = STATUS.get(st.get("name") or "", "ns")
    home = away = None
    for c in comp.get("competitors") or []:
        if c.get("homeAway") == "home":
            home = c
        elif c.get("homeAway") == "away":
            away = c
    if not home or not away:
        return None, None, None
    hs, as_ = score_of(home), score_of(away)
    if kind == "ft" and (hs is None or as_ is None):
        kind = "ns"
    clock = (comp.get("status") or {}).get("displayClock") or ""
    minute = None
    if kind == "live":
        m = re.sub(r"[^0-9]", "", clock)
        minute = m or None
    venue = ((comp.get("venue") or {}).get("fullName") or "").strip() or None
    fx = {
        "id": str(e.get("id")),
        "d": e.get("date") or "",
        "h": str(home.get("team", {}).get("id")),
        "a": str(away.get("team", {}).get("id")),
        "hs": hs, "as": as_, "st": kind, "v": venue,
    }
    if minute:
        fx["min"] = minute
    teams = [team_bits(home.get("team") or {}), team_bits(away.get("team") or {})]
    return fx, teams[0], teams[1]


def fetch_scoreboard(code, year):
    url = ("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%d&limit=1000"
           % (code, year))
    return get(url)


def fetch_month(code, year, month):
    url = ("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%04d%02d&limit=1000"
           % (code, year, month))
    return get(url)


def standings(code):
    return get("https://site.api.espn.com/apis/v2/sports/soccer/%s/standings" % code)


def statistics(code):
    return get("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/statistics" % code)


def build_table(st):
    tables = []
    for child in st.get("children") or []:
        rows = []
        for e in (child.get("standings") or {}).get("entries") or []:
            t = e.get("team") or {}
            vals = {s.get("name"): s.get("value") for s in e.get("stats") or []}
            rows.append({
                "t": str(t.get("id")),
                "n": t.get("displayName") or t.get("name") or "",
                "ab": t.get("abbreviation") or "",
                "p": num(vals.get("gamesPlayed")),
                "w": num(vals.get("wins")),
                "d": num(vals.get("ties")),
                "l": num(vals.get("losses")),
                "gf": num(vals.get("pointsFor")),
                "ga": num(vals.get("pointsAgainst")),
                "gd": num(vals.get("pointDifferential")),
                "pts": num(vals.get("points")),
                "note": note_of(e.get("note")),
                "logo": logo_of(t),
            })
        rows.sort(key=lambda r: (-r["pts"], -r["gd"], -r["gf"], r["n"]))
        for i, r in enumerate(rows):
            r["r"] = i + 1
        name = (child.get("name") or "").strip()
        tables.append({"name": name if name and name.lower() not in ("overall", "total") else "", "rows": rows})
    return tables


def build_leaders(stats_payload, key, limit=15):
    out = []
    for s in stats_payload.get("stats") or []:
        if s.get("name") != key:
            continue
        for ld in (s.get("leaders") or [])[:limit]:
            a = ld.get("athlete") or {}
            t = a.get("team") or {}
            out.append({
                "n": a.get("displayName") or a.get("shortName") or "",
                "aid": str(a.get("id") or ""),
                "t": str(t.get("id") or ""),
                "tn": t.get("displayName") or "",
                "v": num(ld.get("value")),
                "logo": ((t.get("logos") or [{}])[0].get("href") or None),
            })
        break
    return out


AR_CACHE = {}


def load_ar_cache():
    """Arabic names sourced from Arabic Wikipedia (tools/bake_ar_names.py). Absent names stay Latin."""
    global AR_CACHE
    try:
        with open(os.path.join(ROOT, "tools", "ar_names_cache.json"), "r", encoding="utf-8") as f:
            AR_CACHE = {k: v for k, v in json.load(f).items() if v}
    except (OSError, ValueError):
        AR_CACHE = {}


# Arabic Wikipedia marks a disambiguation page with a suffix; such a title is not a
# player's name, so it is rejected and the Latin name stands.
AR_BAD = ("توضيح", "(disambiguation)")


def ar_for(name):
    v = AR_CLUBS.get(name) or AR_CACHE.get(name)
    if v and any(m in v for m in AR_BAD):
        print("  disambiguation title rejected:", v)
        return None
    return v


def write_if_changed(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    old = None
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            old = f.read()
    if old == text:
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return True


def save_asset(url, path):
    if not url or os.path.exists(path):
        return
    data = get_bytes(url)
    if not data or len(data) < 200:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def bake_league(cfg, mode, verbose=True):
    code = cfg["code"]
    path = os.path.join(OUT, code + ".js")
    prev = None
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = f.read()
            m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
            prev = json.loads(m.group(1)) if m else None
        except (OSError, ValueError):
            prev = None

    st = standings(code)
    season = (st.get("season") or {})
    season_year = num(season.get("year"), 0)
    season_name = season.get("displayName") or ""
    m = re.search(r"(\d{4})-(\d{2})", season_name)
    if m:
        season_label = "%s-%s" % (m.group(1), m.group(2))
    else:
        season_label = str(season_year)

    fixtures, teams, logo_url = {}, {}, None
    if mode == "full":
        for y in (season_year, season_year + 1):
            sb = fetch_scoreboard(code, y)
            for lg in sb.get("leagues") or []:
                for l in lg.get("logos") or []:
                    if "dark" not in (l.get("href") or ""):
                        logo_url = logo_url or l.get("href")
            for e in sb.get("events") or []:
                if num(((e.get("season") or {}).get("year")), -1) != season_year:
                    continue
                fx, th, ta = fixture_from_event(e)
                if not fx:
                    continue
                fixtures[fx["id"]] = fx
                for t in (th, ta):
                    if t and t["id"] not in teams:
                        teams[t["id"]] = t
    else:
        today = datetime.datetime.now(datetime.timezone.utc)
        months = [(today.year, today.month)]
        first = today.replace(day=1)
        prev_month = (first - datetime.timedelta(days=1))
        months.append((prev_month.year, prev_month.month))
        for (y, mo) in months:
            sb = fetch_month(code, y, mo)
            for e in sb.get("events") or []:
                if num(((e.get("season") or {}).get("year")), -1) != season_year:
                    continue
                fx, th, ta = fixture_from_event(e)
                if not fx:
                    continue
                fixtures[fx["id"]] = fx
                for t in (th, ta):
                    if t and t["id"] not in teams:
                        teams[t["id"]] = t

    tables = build_table(st)
    for tb in tables:
        for r in tb["rows"]:
            if r["t"] not in teams:
                teams[r["t"]] = {"id": r["t"], "n": r["n"], "ab": r["ab"], "logo": r.get("logo")}
            elif not teams[r["t"]].get("logo"):
                teams[r["t"]]["logo"] = r.get("logo")

    scorers = assists = []
    if mode == "full":
        try:
            stt = statistics(code)
            scorers = build_leaders(stt, "goalsLeaders")
            assists = build_leaders(stt, "assistsLeaders")
        except Exception as e:  # scorers are nice to have, never fatal
            print("  WARN scorers %s: %s" % (code, e))
    elif prev:
        scorers = prev.get("scorers") or []
        assists = prev.get("assists") or []
        logo_url = prev.get("logo_url")

    if prev:
        old_fx = {f["id"]: f for f in prev.get("fixtures") or []}
        merged = dict(old_fx)
        merged.update(fixtures)
        fixtures = merged
        for tid, t in (prev.get("teams") or {}).items():
            teams.setdefault(tid, {"id": tid, "n": t.get("n") or "", "ab": t.get("ab") or ""})
        if not logo_url:
            logo_url = prev.get("logo_url")

    for s in scorers + assists:
        if s["t"] and s["t"] not in teams:
            teams[s["t"]] = {"id": s["t"], "n": s["tn"], "ab": "", "logo": s.get("logo")}
        ar = ar_for(s["n"])
        if ar:
            s["ar"] = ar
        else:
            s.pop("ar", None)

    for tid, t in teams.items():
        save_asset(t.get("logo"), os.path.join(CRESTS, tid + ".png"))

    team_map = {}
    for tid in sorted(teams, key=lambda x: int(x) if x.isdigit() else 0):
        t = teams[tid]
        entry = {"n": t.get("n") or "", "ab": t.get("ab") or "", "c": "img/crests/%s.png" % tid}
        cy = (t.get("slug") or "").split(".")[0] if "." in (t.get("slug") or "") else ""
        if not cy:
            cy = (((prev or {}).get("teams") or {}).get(tid) or {}).get("cy") or ""
        if cy:
            entry["cy"] = cy
        ar = ar_for(t.get("n") or "")
        if ar:
            entry["ar"] = ar
        team_map[tid] = entry

    logo_path = "img/leagues/%s.png" % code
    if logo_url:
        save_asset(logo_url, os.path.join(ROOT, logo_path))

    fx_list = sorted(fixtures.values(), key=lambda f: (f.get("d") or "", int(f["id"]) if f["id"].isdigit() else 0))
    data = {
        "code": code,
        "name": cfg["name"],
        "ar": cfg.get("ar"),
        "season": season_label,
        "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "logo": logo_path if logo_url or os.path.exists(os.path.join(ROOT, logo_path)) else None,
        "logo_url": logo_url,
        "tables": tables,
        "teams": team_map,
        "fixtures": fx_list,
        "scorers": scorers,
        "assists": assists,
    }
    text = ("window.AQ_LEAGUES=window.AQ_LEAGUES||{};AQ_LEAGUES[%s]=%s;\n"
            % (json.dumps(code), json.dumps(data, separators=(",", ":"), ensure_ascii=False, sort_keys=True)))
    changed = write_if_changed(path, text)
    if verbose:
        print("  %-16s %s  %d fixtures, %d teams, %d tables%s"
              % (code, season_label, len(fx_list), len(team_map), len(tables), "" if changed else "  (unchanged)"))
    return {"code": code, "name": cfg["name"], "ar": cfg.get("ar"), "logo": data["logo"],
            "season": season_label, "teams": len(team_map), "fixtures": len(fx_list),
            "updated": data["updated"], "changed": changed}


PL_AR = {"Arsenal": "أرسنال", "Aston Villa": "أستون فيلا", "Bournemouth": "بورنموث", "Brentford": "برينتفورد",
         "Brighton": "برايتون", "Burnley": "بيرنلي", "Chelsea": "تشيلسي", "Crystal Palace": "كريستال بالاس",
         "Everton": "إيفرتون", "Fulham": "فولهام", "Leeds": "ليدز", "Liverpool": "ليفربول",
         "Man City": "مانشستر سيتي", "Man Utd": "مانشستر يونايتد", "Newcastle": "نيوكاسل يونايتد",
         "Nott'm Forest": "نوتنغهام فورست", "Sunderland": "سندرلاند", "Spurs": "توتنهام",
         "West Ham": "وست هام", "Wolves": "وولفرهامبتون"}
PL_AR.update({"Ipswich Town": "إبسويتش تاون", "Ipswich": "إبسويتش تاون", "Hull City": "هال سيتي", "Hull": "هال سيتي", "Coventry City": "كوفنتري سيتي", "Coventry": "كوفنتري سيتي"})


def add_premier_league(data):
    """The Premier League comes from the FPL snapshot (data/data.js), not ESPN."""
    path = os.path.join(ROOT, "data", "data.js")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
    if not m:
        return
    d = json.loads(m.group(1))
    lo, hi = data["from"], data["to"]
    for t in d.get("teams") or []:
        tid = "pl-%s" % t["id"]
        data["teams"][tid] = {"n": t.get("s") or t.get("n"), "ar": PL_AR.get(t.get("n")) or PL_AR.get(t.get("s")),
                              "c": "img/badges/%s.png" % t.get("code")}
    for f in d.get("fixtures") or []:
        day = (f.get("ko") or "")[:10]
        if not day or not (lo <= day <= hi):
            continue
        st = "ft" if f.get("fin") else ("live" if f.get("started") else "ns")
        item = {"l": "pl", "i": "pl-%s" % f["id"], "d": f.get("ko"), "h": "pl-%s" % f["h"],
                "a": "pl-%s" % f["a"], "hs": f.get("hs"), "as": f.get("as"), "s": st}
        if f.get("min"):
            item["m"] = str(f["min"])
        data["fixtures"].append(item)
    data["leagues"].insert(0, {"code": "pl", "name": "Premier League", "ar": "الدوري الإنجليزي الممتاز",
                               "logo": "img/pl-mark.png", "season": "2026-27"})


def build_digest(days_back=1, days_fwd=7):
    """A small file for the homepage: every fixture in the window, all competitions."""
    today = datetime.datetime.now(datetime.timezone.utc).date()
    lo = (today - datetime.timedelta(days=days_back)).isoformat()
    hi = (today + datetime.timedelta(days=days_fwd)).isoformat()
    leagues, fx, teams = [], [], {}
    for cfg in LEAGUES:
        path = os.path.join(OUT, cfg["code"] + ".js")
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
        if not m:
            continue
        d = json.loads(m.group(1))
        leagues.append({"code": d["code"], "name": d["name"], "ar": d["ar"],
                        "logo": d.get("logo"), "season": d.get("season")})
        for tid, t in (d.get("teams") or {}).items():
            teams[tid] = {"n": t.get("n"), "ar": t.get("ar"), "c": t.get("c")}
        for f in d.get("fixtures") or []:
            day = (f.get("d") or "")[:10]
            if lo <= day <= hi:
                item = {"l": d["code"], "i": f["id"], "d": f["d"], "h": f["h"], "a": f["a"],
                        "hs": f.get("hs"), "as": f.get("as"), "s": f.get("st")}
                if f.get("min"):
                    item["m"] = f["min"]
                fx.append(item)
    add_premier_league({"leagues": leagues, "teams": teams, "fixtures": fx, "from": lo, "to": hi})
    fx.sort(key=lambda x: (x.get("d") or "", x["i"]))
    data = {"updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "from": lo, "to": hi, "leagues": leagues, "teams": teams, "fixtures": fx}
    text = ("window.AQ_TODAY=%s;\n" % json.dumps(data, separators=(",", ":"), ensure_ascii=False, sort_keys=True))
    changed = write_if_changed(os.path.join(OUT, "today.js"), text)
    print("  digest: %d fixtures %s..%s%s" % (len(fx), lo, hi, "" if changed else "  (unchanged)"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["full", "live"], default="full")
    ap.add_argument("--only", default="")
    ap.add_argument("--index-only", action="store_true", help="rebuild the index from the files on disk, no fetching")
    ap.add_argument("--limit", type=int, default=0,
                    help="bake at most N competitions this run: missing ones first, then the oldest")
    args = ap.parse_args()

    load_ar_cache()
    print("bake_leagues: mode=%s, %d cached Arabic names" % (args.mode, len(AR_CACHE)))
    cfgs = [] if args.index_only else [c for c in LEAGUES if not args.only or args.only == c["code"]]
    if args.limit:
        def age(c):
            p = os.path.join(OUT, c["code"] + ".js")
            exists = os.path.exists(p)
            return (1 if exists else 0, os.path.getmtime(p) if exists else 0, c.get("tier") or 9)
        cfgs = sorted(cfgs, key=age)[:args.limit]
    index = []
    for cfg in cfgs:
        time.sleep(0.8)  # pacing: this API starts refusing bursts
        try:
            index.append(bake_league(cfg, args.mode))
        except Exception as e:
            print("  FAIL %s: %s" % (cfg["code"], e))
            p = os.path.join(OUT, cfg["code"] + ".js")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    raw = f.read()
                m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
                if m:
                    d = json.loads(m.group(1))
                    index.append({"code": cfg["code"], "name": cfg["name"], "ar": cfg.get("ar"),
                                  "logo": d.get("logo"), "season": d.get("season"),
                                  "teams": len(d.get("teams") or {}), "fixtures": len(d.get("fixtures") or []),
                                  "updated": d.get("updated"), "changed": False})

    if not args.only:
        # the index lists every competition on disk, not only the ones this run
        # touched, so a sliced bake never drops competitions from the rail
        by_code = {c["code"]: c for c in LEAGUES}
        index = []
        for name in sorted(os.listdir(OUT)):
            if not name.endswith(".js") or name.endswith(".sq.js") or name.endswith(".md.js"):
                continue
            if name in ("index.js", "today.js"):
                continue
            code = name[:-3]
            with open(os.path.join(OUT, name), "r", encoding="utf-8") as f:
                raw = f.read()
            m = re.search(r"=\s*(\{.*\});\s*$", raw, re.S)
            if not m:
                continue
            d = json.loads(m.group(1))
            meta = by_code.get(code, {})
            index.append({"code": code, "name": meta.get("name") or d.get("name") or code,
                          "ar": meta.get("ar"), "country": meta.get("country"),
                          "tier": meta.get("tier"), "women": meta.get("women", False),
                          "logo": d.get("logo"), "season": d.get("season"),
                          "teams": len(d.get("teams") or {}), "fixtures": len(d.get("fixtures") or []),
                          "updated": d.get("updated")})
        order = [c["code"] for c in LEAGUES]
        index.sort(key=lambda x: order.index(x["code"]) if x["code"] in order else 999)
        slim = [{k: v for k, v in i.items() if k != "changed"} for i in index]
        text = ("window.AQ_LEAGUE_INDEX=%s;\n"
                % json.dumps(slim, separators=(",", ":"), ensure_ascii=False, sort_keys=True))
        write_if_changed(os.path.join(OUT, "index.js"), text)
        build_digest()
    print("done: %d competitions" % len(index))
    # Keep the exclusion list in step with the data the bake just wrote.
    try:
        import subprocess
        subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_exclusions.py")], check=False)
    except Exception as e:
        print("exclusions: %s" % e)


if __name__ == "__main__":
    main()
