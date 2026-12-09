# Live data proxy (optional)

The FPL API does not send CORS headers, so a browser cannot call it from a static site.
`worker.js` is a tiny Cloudflare Worker that forwards four read-only GET paths and adds CORS.

## What freshness to expect
The FPL API refreshes its own fixture data roughly once a minute during matches. The site polls
every 60 seconds only while a match is in progress, pauses on hidden tabs and backs off after errors.
Realistic freshness is about 1 to 2 minutes. 10 seconds is not possible because the source does not
publish faster. The page shows the time the data was fetched, not a ticking clock.

## Deploy (free plan, about 5 minutes)
1. Create a free Cloudflare account.
2. `npm i -g wrangler`, then `wrangler login`.
3. In this folder run `wrangler deploy`. It prints a URL like `https://aquila-fpl-proxy.<you>.workers.dev`.
4. Put that URL in `js/config.js` as `API_BASE`. Leave it empty to stay on the snapshot.
5. Optional: set `ALLOWED_ORIGIN` in `wrangler.toml` to your site URL.

The free plan allows 100,000 requests per day. The 20 second edge cache means all visitors share
one upstream request per path per 20 seconds.

## Test locally without Cloudflare
`node proxy/dev-proxy.js` starts the same forwarder on port 8787. Set `API_BASE` to `http://localhost:8787`.

## Limits
Only these paths work: `/api/bootstrap-static/`, `/api/fixtures/` (optional `?event=N`),
`/api/event/N/live/`, `/api/element-summary/ID/`. Anything else returns 404.
The proxy is deployed at https://aquila-fpl-proxy.aquilastats.workers.dev and locked to the site origin
(`ALLOWED_ORIGIN`); only https://aquilastats.github.io receives CORS headers.
