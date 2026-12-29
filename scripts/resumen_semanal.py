#!/usr/bin/env python3
"""Resumen semanal para Telegram: apps más vistas de la semana, apps nuevas y totales.

Lee los contadores de visitas de Abacus (el mismo que usa la página), compara con la
foto de la semana pasada guardada en stats/visitas.json y envía el resumen al grupo.
"""
import datetime
import html
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
NS = 'tiomody-tiomodys-github-io'          # mismo espacio que usa index.html
CNT = 'https://abacus.jasoncameron.dev'
SNAP = RAIZ / 'stats' / 'visitas.json'
HOY = datetime.date.today()
e = lambda x: html.escape('' if x is None else str(x))


def leer_apps():
    datos = json.loads((RAIZ / 'apps.json').read_text(encoding='utf-8'))
    return [a for a in datos.get('apps', []) if a.get('id')]


CABECERAS = {
    # Abacus rechaza al identificador por defecto de Python; usamos uno de navegador.
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
    'Accept': 'application/json',
}


def visitas(app_id):
    """Devuelve el total de visitas, 0 si no existe, o None si no se pudo leer.

    Abacus limita las consultas seguidas (HTTP 429): se espera y se reintenta.
    """
    url = f'{CNT}/get/{NS}/{urllib.parse.quote(app_id)}'
    espera = 3
    for intento in range(5):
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
    print(f'[visitas] {app_id}: HTTP 429 (sin respuesta tras reintentos)', file=sys.stderr)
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


def construir(apps, actuales, foto):
    nombres = {a['id']: a.get('name', a['id']) for a in apps}
    total = sum(v for v in actuales.values() if v is not None)
    if foto:
        base = foto.get('visitas', {})
        semana = {i: v - base.get(i, 0) for i, v in actuales.items() if v is not None}
        titulo = 'Más vistas esta semana'
    else:
        semana = {i: v for i, v in actuales.items() if v is not None}
        titulo = 'Más vistas (primer resumen, total acumulado)'
    top = sorted(semana.items(), key=lambda x: -x[1])[:5]
    nuevas = [a for a in apps if nueva_esta_semana(a)]

    l = ['📊 <b>Resumen semanal de TíoMody</b>',
         f'Apps y juegos: {len(apps)}',
         f'Visitas totales: {total}', '',
         f'<b>{e(titulo)}</b>']
    if top and top[0][1] > 0:
        l += [f'{n}. {e(nombres.get(i, i))}: {v}' for n, (i, v) in enumerate(top, 1) if v > 0]
    else:
        l.append('Sin visitas registradas esta semana.')
    l += ['', '<b>Nuevas o actualizadas (últimos 7 días)</b>']
    l += [f'• {e(a.get("name", a["id"]))} ({e(a.get("updated", ""))})' for a in nuevas] or ['Ninguna esta semana.']
    return '\n'.join(l)


def enviar(texto):
    token = os.environ['TELEGRAM_BOT_TOKEN']
    chat = os.environ['TELEGRAM_CHAT_ID']
    datos = urllib.parse.urlencode({
        'chat_id': chat, 'text': texto, 'parse_mode': 'HTML',
        'disable_web_page_preview': 'true'}).encode()
    req = urllib.request.Request(f'https://api.telegram.org/bot{token}/sendMessage', data=datos)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read()).get('ok')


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
        aviso = '⚠️ No se pudieron leer las visitas esta semana. Se revisará el próximo lunes.'
        texto = aviso
        guardar = False
    else:
        texto = construir(apps, actuales, foto)
        guardar = True

    if os.environ.get('SOLO_IMPRIMIR'):
        print(texto)
    else:
        enviar(texto)

    if guardar:
        SNAP.parent.mkdir(parents=True, exist_ok=True)
        SNAP.write_text(json.dumps({
            'fecha': HOY.isoformat(),
            'visitas': {k: v for k, v in actuales.items() if v is not None}},
            ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
