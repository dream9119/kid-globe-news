/* Kid Globe News — offline cache (v3).
   Pages: try the network for up to 3 seconds, otherwise show the saved copy, so the app never hangs.
   Fonts, pictures, PDFs: saved after the first visit. Nothing is loaded from other websites.
   The follow-read speech model (asr/, about 70 MB) is kept in its own cache, so saving it
   never makes a page wait. */
const V = "kgn-v2";
const A = "kgn-asr";
const CORE = ["./", "./manifest.webmanifest", "./icons/icon-192.png", "./icons/icon-512.png", "./fonts/fredoka.woff2", "./fonts/nunito.woff2"];
self.addEventListener("install", e => { e.waitUntil(caches.open(V).then(c => c.addAll(CORE)).catch(() => {})); self.skipWaiting(); });
self.addEventListener("activate", e => {
  e.waitUntil((async () => {
    const ks = await caches.keys();
    await Promise.all(ks.filter(k => k !== V && k !== A).map(k => caches.delete(k)));
    try { const c = await caches.open(V); for (const q of await c.keys()) if (/\/asr\//.test(q.url)) await c.delete(q); } catch (err) {} // moved to their own cache
    await self.clients.claim();
  })());
});
const isAsr = u => /\/asr\//.test(u.pathname);
function save(name, r, res) { if (res && res.ok) { const cp = res.clone(); caches.open(name).then(c => c.put(r, cp)).catch(() => {}); } return res; }
const wait = ms => new Promise(res => setTimeout(() => res(null), ms));
self.addEventListener("fetch", e => {
  const r = e.request;
  if (r.method !== "GET") return;
  const u = new URL(r.url);
  if (u.origin !== location.origin) return;
  if (isAsr(u)) { e.respondWith(caches.open(A).then(c => c.match(r)).catch(() => null).then(m => m || fetch(r).then(res => save(A, r, res)))); return; }
  const page = r.mode === "navigate" || u.pathname.endsWith("/") || u.pathname.endsWith(".html");
  if (page) {
    e.respondWith((async () => {
      const net = fetch(r).then(res => save(V, r, res));
      const cached = await Promise.race([caches.open(V).then(c => c.match(r)).catch(() => null), wait(1500)]);
      if (!cached) return net.catch(async () => (await caches.open(V).then(c => c.match("./")).catch(() => null)) || Response.error());
      const first = await Promise.race([net.catch(() => null), wait(3000)]);
      return first || cached;
    })());
    return;
  }
  e.respondWith(caches.open(V).then(c => c.match(r)).catch(() => null).then(m => m || fetch(r).then(res => save(V, r, res))));
});
