const CACHE = 'prijsjager-v3';
const ASSETS = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './apple-touch-icon.png'];
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  const u = e.request.url;
  if (u.includes('/pp/') || u.includes('/osm/')) return; // proxy-routes: altijd vers
  // Network-first: altijd de laatste versie;cache alleen als offline-fallback.
  // (Cache-first zou een prototype dat actief bewerkt wordt bevriezen op een oude versie.)
  e.respondWith(
    fetch(e.request).then((resp) => {
      const copy = resp.clone();
      if (resp.ok && e.request.url.startsWith(self.location.origin)) {
        caches.open(CACHE).then((c) => c.put(e.request, copy));
      }
      return resp;
    }).catch(() => caches.match(e.request, { ignoreSearch: true }).then((hit) => hit || caches.match('./index.html')))
  );
});
