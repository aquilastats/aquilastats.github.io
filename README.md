# Aquila Stats

A static football statistics site, served as-is from this folder. No build step, no framework, no
external libraries: plain HTML, hand-written CSS and vanilla JavaScript, with the data baked into
JavaScript files by the Python scripts in `tools/`.

The site covers **77 competitions in 41 countries and regions**, 10 of them women's competitions:
tables, fixtures, results, squads, club pages, player pages and top scorers. It is bilingual, English
and Arabic, with Arabic as the default and full right-to-left layout. The Premier League pages carry
match detail (goals, assists, cards, saves, bonus points, expected goals and assists) from the free
Fantasy Premier League API; the Egyptian Premier League has a table and top scorers from public
sources.

## Run it locally

Any static server works. From this folder:

    python3 -m http.server 8000

then open http://localhost:8000/. Serving over http:// rather than opening the files directly keeps the
service worker and the data loading behaving as they do in production.

## Refresh the data

The scripts in `tools/` use only the Python standard library:

    python3 tools/update_data.py                 # Premier League snapshot (FPL)
    python3 tools/bake_leagues.py --mode=live    # every competition, this month's scores
    python3 tools/bake_leagues.py --mode=full    # every competition, fixtures and tables
    python3 tools/build_exclusions.py            # rebuild data/excluded.js

They write into `data/`. Everything in `data/` except `data/ar_clubs.js` and `data/egypt.js` is
generated; those two are maintained by hand.

## Deploy

GitHub Pages, from the `main` branch, repository root. `_config.yml` keeps `tools/` off the published
site. `.github/workflows/bake.yml` runs the bake on a schedule and on every push, commits the result to
`main`, and Pages publishes it.

## Layout

    *.html              one file per page
    css/                hand-written stylesheets
    js/                 hand-written scripts (common helpers, i18n, Arabic strings, live proxy client)
    data/               baked data plus two hand-maintained files
    img/                crests, badges, league marks, player photos, icons
    fonts/              self-hosted web fonts and their licences
    proxy/              optional Cloudflare Worker for live Premier League scores
    tools/              the Python bake, not published
