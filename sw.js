// Service worker de TíoMody: permite instalar la tienda y abrirla sin conexión.
const CACHE = 'tiomody-v1';
const SHELL = ['./', 'index.html', 'manifest.json', 'icon-192.png', 'icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  // Solo guardamos archivos de este mismo sitio. Anuncios, fuentes y APIs externas van directo a la red.
  if (url.origin !== self.location.origin) return;

  // Catálogo y página: primero la red (para ver apps nuevas), y si no hay conexión, la copia guardada.
  const esPagina = req.mode === 'navigate' || url.pathname.endsWith('/') || url.pathname.endsWith('index.html') || url.pathname.includes('/app/') || url.pathname.endsWith('catalogo.html');
  const esCatalogo = url.pathname.endsWith('apps.json');
  if (esPagina || esCatalogo) {
    const clave = esCatalogo ? url.origin + url.pathname : 'index.html';
    e.respondWith(
      fetch(req).then(res => {
        if (res.ok) {
          const copia = res.clone();
          e.waitUntil(caches.open(CACHE).then(c => c.put(clave, copia)).catch(() => {}));
        }
        return res;
      }).catch(() => caches.match(clave).then(r => r || caches.match('index.html')))
    );
    return;
  }

  // Imágenes e iconos: primero la copia guardada, si no existe se descargan y se guardan.
  e.respondWith(
    caches.match(req).then(hit => hit || fetch(req).then(res => {
      if (res.ok) {
        const copia = res.clone();
        e.waitUntil(caches.open(CACHE).then(c => c.put(req, copia)).catch(() => {}));
      }
      return res;
    }))
  );
});
