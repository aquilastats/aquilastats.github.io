/* Caches the app shell so the site opens offline.
   Pages and data: network first, but never wait more than 3 seconds - then the
   saved copy is used, so a weak connection cannot leave the screen empty.
   Pictures and fonts: saved copy first, they do not change.
   The cache has a size limit and the old one is deleted on activation. */
const V = "aq-d79d6c72";
const LIMIT = 200;
const SHELL = [
  "index.html","links.html","match.html","table.html","team.html","player.html","favourites.html",
  "about.html","matches.html","leagues.html","club.html","fixture.html","p.html","egypt.html",
  "quiz.html","offline.html","privacy.html",
  "css/site.css",
  "js/boot.js","js/store.js","js/ar.js","js/i18n.js","js/config.js","js/common.js","js/live.js",
  "js/search.js","js/digits.js","js/teamcolors.js","js/teamcolors2.js",
  "fonts/roboto-400.woff2","fonts/roboto-500.woff2","fonts/roboto-700.woff2",
  "fonts/inter-latin.woff2","fonts/inter-latin-ext.woff2","fonts/noto-ar-Regular.woff2","fonts/noto-ar-Bold.woff2",
  "data/data.js","data/images.js","data/ar_clubs.js","data/excluded.js","data/leagues/today.js",
  "data/leagues/index.js","data/photos.js","data/pl_squads.js","data/egypt.js","data/egypt_fifa.js",
  "data/egypt_stats.js","data/search_extra.js",
  "img/leagues/egypt.png","img/silhouette.svg","img/wordmark-cream.png","img/eagle-cream.png",
  "img/favicon.png","img/pl-mark.png","manifest.webmanifest"
];

const cachePut = (req, res) => {
  if (res && res.ok) {
    const copy = res.clone();
    caches.open(V).then(c => c.put(req, copy).then(() => trim(c)).catch(() => {}));
  }
  return res;
};
async function trim(c) {
  const keys = await c.keys();
  if (keys.length > LIMIT) for (const k of keys.slice(0, keys.length - LIMIT)) await c.delete(k);
}
function timeout(ms) {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), ms);
  return { signal: ctl.signal, done: () => clearTimeout(t) };
}

self.addEventListener("install", e => {
  e.waitUntil(
    caches.open(V)
      .then(c => Promise.all(SHELL.map(u => c.add(u).catch(() => {}))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== V).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  const isPage = req.mode === "navigate" || /\.html$|\/$/.test(url.pathname);
  const isData = /\/data\//.test(url.pathname);

  if (isPage || isData) {
    const t = timeout(3000);
    e.respondWith(
      fetch(req, { signal: t.signal })
        .then(res => { t.done(); return cachePut(req, res); })
        .catch(() => {
          t.done();
          return caches.match(req, { ignoreSearch: true }).then(hit =>
            hit || (isPage ? caches.match("offline.html") : new Response("", { status: 504 }))
          );
        })
    );
    return;
  }

  e.respondWith(
    caches.match(req).then(hit =>
      hit || fetch(req).then(res => cachePut(req, res)).catch(() => new Response("", { status: 504 }))
    )
  );
});
