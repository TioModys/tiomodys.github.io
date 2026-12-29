#!/usr/bin/env python3
"""Resumen semanal para Telegram: apps más vistas con sus iconos, apps nuevas y totales.

Lee los contadores de visitas de Abacus (el mismo que usa la página), compara con la
foto de la semana pasada guardada en stats/visitas.json y envía una imagen con los
iconos de las más vistas y el resumen como texto.
"""
import datetime
import html
import io
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

try:
    from PIL import Image, ImageDraw, ImageFont
    HAY_PIL = True
except ImportError:
    HAY_PIL = False

RAIZ = pathlib.Path(__file__).resolve().parent.parent
NS = 'tiomody-tiomodys-github-io'          # mismo espacio que usa index.html
CNT = 'https://abacus.jasoncameron.dev'
BASE = 'https://tiomodys.github.io'
SNAP = RAIZ / 'stats' / 'visitas.json'
HOY = datetime.date.today()
MEDALLAS = ['🥇', '🥈', '🥉', '4️⃣', '5️⃣']
CABECERAS = {
    # Abacus rechaza el identificador por defecto de Python; usamos uno de navegador.
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
    'Accept': 'application/json,image/*,*/*',
}
e = lambda x: html.escape('' if x is None else str(x))


def leer_apps():
    datos = json.loads((RAIZ / 'apps.json').read_text(encoding='utf-8'))
    return [a for a in datos.get('apps', []) if a.get('id')]


def visitas(app_id):
    """Devuelve el total de visitas, 0 si no existe, o None si no se pudo leer.

    Abacus limita las consultas seguidas (HTTP 429): se espera y se reintenta.
    """
    url = f'{CNT}/get/{NS}/{urllib.parse.quote(app_id)}'
    espera = 3
    for _ in range(5):
        try:
            req = urllib.request.Request(url, headers=CABECERAS)
            with urllib.request.urlopen(req, timeout=15) as r:
                return int(json.loads(r.read()).get('value', 0))
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return 0
            if err.code == 429:
                try:
                    espera = max(espera, int(err.headers.get('Retry-After', espera)))
                except (TypeError, ValueError):
                    pass
                time.sleep(min(espera, 60))
                espera *= 2
                continue
            print(f'[visitas] {app_id}: HTTP {err.code}', file=sys.stderr)
            return None
        except Exception as err:
            print(f'[visitas] {app_id}: {type(err).__name__}: {err}', file=sys.stderr)
            time.sleep(espera)
            espera *= 2
    print(f'[visitas] {app_id}: sin respuesta tras reintentos', file=sys.stderr)
    return None


def leer_foto():
    try:
        return json.loads(SNAP.read_text(encoding='utf-8'))
    except Exception:
        return None


def nueva_esta_semana(a):
    try:
        f = datetime.date.fromisoformat(str(a.get('updated', ''))[:10])
    except ValueError:
        return False
    return 0 <= (HOY - f).days <= 7


def fuente(tam):
    for ruta in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
                 '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf']:
        try:
            return ImageFont.truetype(ruta, tam)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=tam)
    except TypeError:
        return ImageFont.load_default()


def icono_imagen(a, tam):
    """Descarga el icono de la app. Si no se puede, dibuja una ficha con la inicial."""
    ic = str(a.get('icon') or '')
    if ic.startswith('http'):
        url = ic
    elif re.search(r'[/.]', ic):
        url = BASE + '/' + ic.lstrip('./')
    else:
        url = ''
    if url:
        try:
            req = urllib.request.Request(url, headers=CABECERAS)
            with urllib.request.urlopen(req, timeout=10) as r:
                return Image.open(io.BytesIO(r.read())).convert('RGBA').resize((tam, tam))
        except Exception as err:
            print(f'[icono] {a.get("id")}: {type(err).__name__}', file=sys.stderr)
    img = Image.new('RGBA', (tam, tam), (22, 160, 90, 255))
    d = ImageDraw.Draw(img)
    f = fuente(int(tam * 0.5))
    inicial = (a.get('name') or '?')[:1].upper()
    x0, y0, x1, y1 = d.textbbox((0, 0), inicial, font=f)
    d.text(((tam - (x1 - x0)) / 2 - x0, (tam - (y1 - y0)) / 2 - y0), inicial, font=f, fill=(255, 255, 255, 255))
    return img


def redondear(img, tam, radio):
    mascara = Image.new('L', (tam, tam), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, tam - 1, tam - 1], radius=radio, fill=255)
    base = Image.new('RGBA', (tam, tam), (0, 0, 0, 0))
    base.paste(img, (0, 0), mascara)
    return base


def imagen_top(top, por_id):
    """Une los iconos de las más vistas en una fila, con su medalla de posición."""
    tam, pad = 180, 26
    n = len(top)
    lienzo = Image.new('RGBA', (n * tam + (n + 1) * pad, tam + 2 * pad), (232, 237, 244, 255))
    d = ImageDraw.Draw(lienzo)
    f = fuente(34)
    for k, (app_id, _) in enumerate(top):
        ic = redondear(icono_imagen(por_id.get(app_id, {'id': app_id}), tam), tam, int(tam * 0.22))
        x = pad + k * (tam + pad)
        y = pad
        lienzo.alpha_composite(ic, (x, y))
        d.ellipse([x - 10, y - 10, x + 44, y + 44], fill=(22, 160, 90, 255), outline=(255, 255, 255, 255), width=4)
        d.text((x + 17 - 9, y + 17 - 19), str(k + 1), font=f, fill=(255, 255, 255, 255))
    buf = io.BytesIO()
    lienzo.convert('RGB').save(buf, 'PNG')
    return buf.getvalue()


def construir(apps, actuales, foto):
    """Devuelve (texto, top) donde top es la lista de (id, visitas) de la semana."""
    nombres = {a['id']: a.get('name', a['id']) for a in apps}
    total = sum(v for v in actuales.values() if v is not None)
    if foto:
        base = foto.get('visitas', {})
        semana = {i: v - base.get(i, 0) for i, v in actuales.items() if v is not None}
        titulo = 'Más vistas esta semana'
    else:
        semana = {i: v for i, v in actuales.items() if v is not None}
        titulo = 'Más vistas (primer resumen, total acumulado)'
    top = [(i, v) for i, v in sorted(semana.items(), key=lambda x: -x[1])[:5] if v > 0]

    l = ['📊 <b>Resumen semanal de TíoMody</b>',
         f'📦 Apps y juegos: {len(apps)}',
         f'👀 Visitas totales: {total}', '',
         f'🏆 <b>{e(titulo)}</b>']
    if top:
        l += [f'{MEDALLAS[k]} {e(nombres.get(i, i))}: {v} 👀' for k, (i, v) in enumerate(top)]
    else:
        l.append('😴 Sin visitas registradas esta semana.')

    nuevas = [a for a in apps if nueva_esta_semana(a)]
    l += ['', '🆕 <b>Nuevas o actualizadas (últimos 7 días)</b>']
    if nuevas:
        for a in nuevas[:8]:
            icono = '🎮' if a.get('type') == 'juego' else '📱'
            l.append(f'{icono} {e(a.get("name", a["id"]))} ({e(a.get("updated", ""))})')
        if len(nuevas) > 8:
            l.append(f'➕ y {len(nuevas) - 8} más')
    else:
        l.append('😴 Ninguna esta semana.')
    l += ['', '🔥 ¡Revisa las novedades en la tienda!']
    return '\n'.join(l), top


def _multipart(campos, archivo_nombre, archivo_bytes):
    limite = uuid.uuid4().hex
    cuerpo = b''
    for k, v in campos.items():
        cuerpo += (f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n').encode('utf-8')
        cuerpo += str(v).encode('utf-8') + b'\r\n'
    cuerpo += (f'--{limite}\r\nContent-Disposition: form-data; name="photo"; filename="{archivo_nombre}"\r\n'
               'Content-Type: image/png\r\n\r\n').encode('utf-8')
    cuerpo += archivo_bytes + b'\r\n' + f'--{limite}--\r\n'.encode('utf-8')
    return cuerpo, f'multipart/form-data; boundary={limite}'


def _telegram(metodo, datos=None, cabeceras=None):
    token = os.environ['TELEGRAM_BOT_TOKEN']
    req = urllib.request.Request(f'https://api.telegram.org/bot{token}/{metodo}',
                                 data=datos, headers=cabeceras or {})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read()).get('ok')


def enviar_texto(texto):
    datos = urllib.parse.urlencode({
        'chat_id': os.environ['TELEGRAM_CHAT_ID'], 'text': texto,
        'parse_mode': 'HTML', 'disable_web_page_preview': 'true'}).encode()
    return _telegram('sendMessage', datos)


def enviar_foto(png, pie):
    campos = {'chat_id': os.environ['TELEGRAM_CHAT_ID'], 'caption': pie, 'parse_mode': 'HTML'}
    cuerpo, tipo = _multipart(campos, 'top.png', png)
    return _telegram('sendPhoto', cuerpo, {'Content-Type': tipo})


def enviar(texto, top, por_id):
    """Envía la imagen con los iconos y el texto como pie. Si algo falla, manda solo texto."""
    if HAY_PIL and top:
        try:
            png = imagen_top(top, por_id)
            if len(texto) > 1000:
                texto = texto[:1000].rsplit('\n', 1)[0]
            if enviar_foto(png, texto):
                return True
        except Exception as err:
            print(f'[foto] {type(err).__name__}: {err}', file=sys.stderr)
    return enviar_texto(texto)


def main():
    apps = leer_apps()
    actuales = {}
    for a in apps:
        actuales[a['id']] = visitas(a['id'])
        time.sleep(1)   # pausa entre consultas para no pasar el límite de Abacus
    leidas = sum(v is not None for v in actuales.values())
    print(f'Visitas leídas: {leidas} de {len(apps)}', file=sys.stderr)
    foto = leer_foto()

    if leidas < len(apps) * 0.5:
        texto = '⚠️ No se pudieron leer las visitas esta semana. Se revisará el próximo lunes.'
        top, guardar = [], False
    else:
        texto, top = construir(apps, actuales, foto)
        guardar = True

    if os.environ.get('SOLO_IMPRIMIR'):
        print(texto)
    else:
        por_id = {a['id']: a for a in apps}
        enviar(texto, top, por_id)

    if guardar:
        SNAP.parent.mkdir(parents=True, exist_ok=True)
        SNAP.write_text(json.dumps({
            'fecha': HOY.isoformat(),
            'visitas': {k: v for k, v in actuales.items() if v is not None}},
            ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
