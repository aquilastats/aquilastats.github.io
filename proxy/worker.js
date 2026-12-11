/* Aquila Stats: minimal CORS proxy for the public Fantasy Premier League API.
   Runs on Cloudflare Workers (free plan). Read-only, GET only, a short allow-list of paths,
   a short edge cache so many visitors cost the FPL API one request per TTL. No keys, no storage.
   CORS is locked to the Aquila site: only that origin gets an access-control-allow-origin header. */
const ORIGIN = "https://fantasy.premierleague.com";
const SITE = "https://aquilastats.github.io";
const ALLOWED = [
  /^\/api\/bootstrap-static\/$/,
  /^\/api\/fixtures\/$/,
  /^\/api\/event\/\d{1,2}\/live\/$/,
  /^\/api\/element-summary\/\d{1,4}\/$/
];
// 30 seconds: the FPL API refreshes about once a minute, so a shorter edge cache
// only multiplies upstream calls. A tab polls once a minute while a match is in
// progress and not at all otherwise, so the free 100k/day budget is spent on live
// minutes rather than on idle visitors.
const TTL = 30; // seconds

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const allowed = (env && env.ALLOWED_ORIGIN) || SITE;
    const reqOrigin = req.headers.get("origin");
    const cors = {
      "access-control-allow-methods": "GET, OPTIONS",
      "access-control-allow-headers": "accept",
      "access-control-max-age": "86400",
      "vary": "origin"
    };
    if (reqOrigin === allowed) cors["access-control-allow-origin"] = allowed;
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    if (req.method !== "GET") return new Response("method not allowed", { status: 405, headers: cors });
    if (!ALLOWED.some(r => r.test(url.pathname))) return new Response("not found", { status: 404, headers: cors });
    if (url.pathname === "/api/fixtures/") {
      const ev = url.searchParams.get("event");
      if (ev !== null && !/^\d{1,2}$/.test(ev)) return new Response("bad event", { status: 400, headers: cors });
    }
    const target = ORIGIN + url.pathname + (url.pathname === "/api/fixtures/" && url.searchParams.get("event") ? "?event=" + url.searchParams.get("event") : "");
    const upstream = await fetch(target, {
      headers: { "user-agent": "aquila-stats-proxy", "accept": "application/json" },
      cf: { cacheTtl: TTL, cacheEverything: true }
    });
    const h = new Headers(cors);
    h.set("content-type", upstream.headers.get("content-type") || "application/json");
    h.set("cache-control", "public, max-age=" + TTL);
    if (upstream.status === 429 || upstream.status >= 500) h.set("retry-after", upstream.headers.get("retry-after") || "30");
    return new Response(upstream.body, { status: upstream.status, headers: h });
  }
};
