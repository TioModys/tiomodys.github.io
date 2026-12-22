#!/usr/bin/env python3
"""Genera páginas estáticas para buscadores a partir de apps.json.

Crea: app/<id>.html (una por app), catalogo.html, sitemap.xml y robots.txt.
Se ejecuta sola con la acción .github/workflows/paginas.yml cada vez que cambia apps.json.
"""
import html
import json
import pathlib
import re
import datetime

BASE = 'https://tiomodys.github.io'   # Cambia esto si usas un dominio propio
RAIZ = pathlib.Path(__file__).resolve().parent.parent
def e(x):
    return html.escape('' if x is None else str(x), quote=True)

datos = json.loads((RAIZ / 'apps.json').read_text(encoding='utf-8'))
apps = [a for a in datos.get('apps', []) if re.fullmatch(r'[a-z0-9][a-z0-9-]{0,80}', a.get('id') or '')]
hoy = datetime.date.today().isoformat()

CSS = """
:root{--bg:#e8edf4;--t:#1e2633;--m:#6c7689;--a:#16a05a;--sh:9px 9px 18px #c3c9d4,-9px -9px 18px #fff}
@media (prefers-color-scheme:dark){:root{--bg:#262b35;--t:#e7eaf0;--m:#98a2b3;--a:#34d399;--sh:9px 9px 18px #1b1f27,-9px -9px 18px #323846}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--t);font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.55}
.w{max-width:640px;margin:0 auto;padding:18px}
a{color:var(--a)}
.logo{font-weight:800;text-decoration:none;color:var(--t);font-size:20px;display:inline-block;margin:6px 0 10px}
.card{background:var(--bg);box-shadow:var(--sh);border-radius:24px;padding:20px;margin:16px 0}
.top{display:flex;gap:16px;align-items:center}
.ico{width:96px;height:96px;border-radius:24%;background:var(--bg);box-shadow:var(--sh);display:flex;align-items:center;justify-content:center;overflow:hidden;font-size:44px;flex:none}
.ico img{width:100%;height:100%;object-fit:cover}
h1{font-size:24px;line-height:1.2;margin:0 0 4px}
h2{font-size:18px;margin:18px 0 8px}
.m{color:var(--m);font-size:14px;margin:2px 0}
.btn{display:block;text-align:center;padding:15px;border-radius:22px;background:var(--bg);box-shadow:var(--sh);color:var(--a);font-weight:700;text-decoration:none;margin:18px 0}
.stats{display:flex;justify-content:space-around;text-align:center;margin-top:18px}
.stats b{display:block;font-size:16px}
.stats small{color:var(--m);font-size:12px}
.aviso{font-size:14px;color:var(--m);margin-top:14px}
.desc{white-space:pre-line}
.lista{list-style:none;padding:0;margin:0}
.lista li{margin:8px 0}
"""

def icono(a):
    ic = a.get('icon') or ''
    if re.search(r'[/.]', ic):
        return f'<img src="{e(ic)}" alt="{e(a["name"])}">'
    return e(ic or '📱')

def resumen(texto, n=155):
    t = re.sub(r'\s+', ' ', texto or '').strip()
    return t if len(t) <= n else t[:n - 1].rsplit(' ', 1)[0] + '…'

def envoltura(titulo, desc, canonica, cuerpo, ld=None, imagen=None):
    img = f'<meta property="og:image" content="{e(imagen)}">' if imagen else ''
    ldh = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else ''
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(desc)}">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{e(canonica)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(canonica)}">
<meta property="og:site_name" content="TíoMody">
{img}
<meta name="twitter:card" content="summary">
<link rel="icon" href="{BASE}/icon-192.png">
<style>{CSS}</style>
{ldh}
</head>
<body>
<div class="w">
<a class="logo" href="{BASE}/">TíoMody</a>
{cuerpo}
</div>
</body>
</html>
"""

def pagina_app(a):
    nombre, cid = a['name'], a['id']
    titulo = f"{nombre} para Android: descargar gratis | TíoMody"
    desc = resumen(a.get('desc') or f"{nombre}, {a.get('cat', '')} para Android en TíoMody.")
    canonica = f"{BASE}/app/{cid}.html"
    destino = f"{BASE}/#{cid}"
    imagen = a.get('cover') or a.get('icon') or ''
    if not imagen.startswith('http'):
        imagen = f"{BASE}/icon-512.png"
    ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": nombre,
        "operatingSystem": "Android",
        "applicationCategory": a.get('cat') or 'Application',
        "softwareVersion": a.get('version') or '',
        "fileSize": a.get('size') or '',
        "description": resumen(a.get('desc') or nombre, 300),
        "url": canonica,
        "image": imagen,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }
    if a.get('updated'):
        ld["dateModified"] = a['updated']
    if a.get('play'):
        ld["sameAs"] = a['play']
    aviso = ('<p class="aviso">Esta es una versión modificada (MOD). Úsala bajo tu responsabilidad.</p>'
             if a.get('mod') in (True, 'True', 'true') else '')
    partes_desc = [p.strip() for p in (a.get('desc') or '').split('\n') if p.strip()]
    desc_html = ''.join(f'<p>{e(p)}</p>' for p in partes_desc) or f'<p>{e(desc)}</p>'
    cuerpo = f"""
<div class="card">
  <div class="top">
    <div class="ico">{icono(a)}</div>
    <div>
      <h1>{e(nombre)}</h1>
      <p class="m">{e(a.get('cat', ''))}</p>
      <p class="m">Versión {e(a.get('version', ''))} · {e(a.get('size', ''))}</p>
    </div>
  </div>
  <div class="stats">
    <div><b>{e(a.get('rating', '–'))} ★</b><small>Calificación</small></div>
    <div><b>{e(a.get('size', '–'))}</b><small>Tamaño</small></div>
    <div><b>{e(a.get('version', '–'))}</b><small>Versión</small></div>
  </div>
  <a class="btn" href="{e(destino)}">Ver y descargar {e(nombre)} en TíoMody</a>
  {aviso}
</div>
<h2>Acerca de esta app</h2>
<div class="card desc">{desc_html}</div>
<p><a href="{BASE}/catalogo.html">Ver todo el catálogo de apps y juegos</a></p>
"""
    return titulo, desc, canonica, cuerpo, ld, imagen

app_dir = RAIZ / 'app'
app_dir.mkdir(exist_ok=True)
for viejo in app_dir.glob('*.html'):
    viejo.unlink()

for a in apps:
    titulo, desc, canonica, cuerpo, ld, imagen = pagina_app(a)
    (app_dir / f"{a['id']}.html").write_text(
        envoltura(titulo, desc, canonica, cuerpo, ld, imagen), encoding='utf-8')

# Catálogo con enlaces internos a todas las apps (ayuda a que los buscadores las encuentren)
items = '\n'.join(
    f'<li><a href="app/{e(a["id"])}.html">{e(a["name"])}</a> <span class="m">· {e(a.get("cat", ""))}</span></li>'
    for a in apps)
cat_cuerpo = f'<h1>Catálogo de apps y juegos</h1><p class="m">{len(apps)} apps y juegos para Android</p><ul class="lista card">{items}</ul>'
(RAIZ / 'catalogo.html').write_text(envoltura(
    'Catálogo de apps y juegos para Android | TíoMody',
    'Lista completa de apps y juegos para Android publicados en TíoMody.',
    f'{BASE}/catalogo.html', cat_cuerpo), encoding='utf-8')

# Sitemap
urls = [(f'{BASE}/', hoy), (f'{BASE}/catalogo.html', hoy)]
urls += [(f"{BASE}/app/{a['id']}.html", a.get('updated') or hoy) for a in apps]
xml = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
xml += [f'  <url><loc>{e(u)}</loc><lastmod>{f}</lastmod></url>' for u, f in urls]
xml.append('</urlset>')
(RAIZ / 'sitemap.xml').write_text('\n'.join(xml) + '\n', encoding='utf-8')

(RAIZ / 'robots.txt').write_text(
    f'User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n', encoding='utf-8')

print(f'{len(apps)} páginas de apps, catálogo, sitemap con {len(urls)} URLs y robots.txt generados')
