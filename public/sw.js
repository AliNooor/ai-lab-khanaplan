// Lets the app open without internet. Pages come from the network first, so an update
// shows at once, and from the saved copy when there is no connection.
const CACHE = 'khanaplan-4';
const FILES = ['/', '/styles.css', '/manifest.webmanifest', '/fonts/instrument-sans.woff2', '/icons/icon-192.png',
  '/js/app.js', '/js/api.js', '/js/account.js', '/js/config.js', '/js/store.js', '/js/views.js'];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(FILES.map((file) => new Request(file, { cache: 'reload' })))).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(caches.keys()
    .then((names) => Promise.all(names.filter((name) => name !== CACHE).map((name) => caches.delete(name))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/sb/')) return;
  const isMeta = url.pathname === '/api/meta'; // the dish list is useful offline too
  if (url.pathname.startsWith('/api/') && !isMeta) return;
  event.respondWith(
    // 'no-cache' asks the server if the file changed, so old and new files never mix.
    fetch(event.request, { cache: 'no-cache' }).then((response) => {
      if (response.ok) {
        const copy = response.clone();
        event.waitUntil(caches.open(CACHE).then((cache) => cache.put(event.request, copy)));
      }
      return response;
    }).catch(async () => (await caches.match(event.request, { ignoreSearch: true })) ?? Response.error()),
  );
});
