/* Kid Globe News — offline cache (v2).
   Pages: try the network for up to 3 seconds, otherwise show the saved copy, so the app never hangs.
   Fonts, pictures, PDFs: saved after the first visit. Nothing is loaded from other websites. */
const V = "kgn-v2";
const CORE = ["./", "./manifest.webmanifest", "./icons/icon-192.png", "./icons/icon-512.png", "./fonts/fredoka.woff2", "./fonts/nunito.woff2"];
self.addEventListener("install", e => { e.waitUntil(caches.open(V).then(c => c.addAll(CORE)).catch(() => {})); self.skipWaiting(); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
function save(r, res) { if (res && res.ok) { const cp = res.clone(); caches.open(V).then(c => c.put(r, cp)); } return res; }
self.addEventListener("fetch", e => {
  const r = e.request;
  if (r.method !== "GET") return;
  const u = new URL(r.url);
  if (u.origin !== location.origin) return;
  const page = r.mode === "navigate" || u.pathname.endsWith("/") || u.pathname.endsWith(".html");
  if (page) {
    e.respondWith((async () => {
      const cached = await caches.match(r);
      const net = fetch(r).then(res => save(r, res));
      if (!cached) return net.catch(() => caches.match("./"));
      const timeout = new Promise(res => setTimeout(() => res(null), 3000));
      const first = await Promise.race([net.catch(() => null), timeout]);
      return first || cached;
    })());
    return;
  }
  e.respondWith(caches.match(r).then(m => m || fetch(r).then(res => save(r, res))));
});
