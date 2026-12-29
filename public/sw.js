const CACHE = 'dako-static-v18';
const ASSETS = [
  './', './index.html', './style.css', './app.js', './manifest.webmanifest',
  './icons/icon.svg', './icons/icon-180.png', './icons/icon-192.png', './icons/icon-512.png',
];

self.addEventListener('install', (event) => {
  self.skipWaiting();
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(
    ASSETS.map((path) => new Request(path, { cache: 'reload' })),
  )));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(
    keys.filter((key) => key.startsWith('dako-static-') && key !== CACHE)
      .map((key) => caches.delete(key)),
  )).then(() => self.clients.claim()));
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  url.hash = '';
  if (event.request.method !== 'GET' || url.origin !== self.location.origin) return;
  // Hashed font files never change, so cache them on first use for offline rendering.
  if (/\/assets\/[^/]+\.woff2?$/.test(url.pathname)) {
    event.respondWith(caches.open(CACHE).then(async (cache) => {
      const cached = await cache.match(event.request);
      if (cached) return cached;
      const response = await fetch(event.request);
      if (response.ok) cache.put(event.request, response.clone());
      return response;
    }));
    return;
  }
  if (!ASSETS.some((path) => new URL(path, self.registration.scope).href === url.href)) return;
  // Pages serves fixed asset names with max-age=600; revalidate so deploys show up immediately.
  event.respondWith(fetch(event.request, { cache: 'no-cache' }).catch(async () => {
    const cache = await caches.open(CACHE);
    return cache.match(url.href, { ignoreVary: true });
  }));
});
