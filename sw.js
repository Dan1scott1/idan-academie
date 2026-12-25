/* iDan Académie : lecture hors ligne.
   Les pages et les cours sont pris sur le réseau en priorité, puis gardés pour une lecture sans connexion.
   Le serveur (Google) n'est jamais mis en cache : connexion, demandes et paiements restent toujours en ligne. */
const CACHE = 'idan-v2';
const BASE = new URL('./', self.location).pathname;
const SOCLE = ['', 'index.html', 'manifest.webmanifest', 'dan.jpg', 'data/catalog.json',
  'marque/logo-blanc.svg', 'marque/logo-bleu.svg', 'marque/symbole-blanc.svg', 'marque/icone-application.svg', 'marque/icone-192.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SOCLE.map(f => BASE + f))).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  const reseauDabord = req.mode === 'navigate' || url.pathname.endsWith('.json') || url.pathname.endsWith('.html') || url.pathname === BASE;
  if (reseauDabord) {
    e.respondWith(fetch(req).then(r => {
      if (r.ok) { const copie = r.clone(); caches.open(CACHE).then(c => c.put(req.mode === 'navigate' ? BASE : req, copie)); }
      return r;
    }).catch(() => caches.match(req.mode === 'navigate' ? BASE : req, { ignoreSearch: true }).then(r => r || caches.match(BASE))));
  } else {
    e.respondWith(caches.match(req).then(r => r || fetch(req).then(n => {
      if (n.ok) { const copie = n.clone(); caches.open(CACHE).then(c => c.put(req, copie)); }
      return n;
    })));
  }
});
