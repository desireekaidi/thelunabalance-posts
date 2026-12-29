"""Pinterest-API für The Luna Balance (läuft nur in der GitHub-Aktion „Pinterest“).

Aktionen (Umgebungsvariable AKTION):
  anmelden    Code von /pinterest-anmeldung gegen Zugangsschlüssel tauschen und verschlüsselt speichern
  konto       Kontoname und Pinnwände anzeigen (prüft, ob die Anmeldung klappt)
  test-pin    einen Test-Pin auf einer Pinnwand anlegen (BOARD_ID oder erste Pinnwand)

Das Repo ist öffentlich. Zugangsschlüssel liegen deshalb nie im Klartext darin:
pinterest/token-<umgebung>.enc ist mit dem GitHub-Secret PINTEREST_TOKEN_KEY verschlüsselt.
SANDBOX=1 nutzt api-sandbox.pinterest.com (Test-Zugang), sonst api.pinterest.com."""
import base64, hashlib, json, os, sys, time
import requests
from cryptography.fernet import Fernet

APP_ID = os.environ['PINTEREST_APP_ID'].strip()
APP_SECRET = os.environ['PINTEREST_APP_SECRET'].strip()
TOKEN_KEY = os.environ['PINTEREST_TOKEN_KEY'].strip()
if len(TOKEN_KEY) < 32: sys.exit('Secret PINTEREST_TOKEN_KEY fehlt oder ist kürzer als 32 Zeichen.')
SANDBOX = os.environ.get('SANDBOX', '1') in ('1', 'true', 'True')
API = 'https://api-sandbox.pinterest.com/v5' if SANDBOX else 'https://api.pinterest.com/v5'
TOKEN_API = API  # laut Doku kommen Sandbox-Schlüssel von api-sandbox.pinterest.com
REDIRECT = 'https://thelunabalance.com/pinterest-anmeldung'
DATEI = os.path.join('pinterest', 'token-sandbox.enc' if SANDBOX else 'token.enc')
fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(('luna-pinterest:' + TOKEN_KEY).encode()).digest()))


def speichern(t):
    t['gespeichert'] = int(time.time())
    os.makedirs('pinterest', exist_ok=True)
    open(DATEI, 'wb').write(fernet.encrypt(json.dumps(t).encode()))


def laden():
    if not os.path.exists(DATEI):
        sys.exit('Noch keine Anmeldung gespeichert. Zuerst Aktion „anmelden“ ausführen.')
    return json.loads(fernet.decrypt(open(DATEI, 'rb').read()))


def token_anfrage(daten):
    r = requests.post(TOKEN_API + '/oauth/token', auth=(APP_ID, APP_SECRET), data=daten, timeout=30)
    if r.status_code != 200:
        sys.exit(f'Pinterest lehnt den Token-Tausch ab ({r.status_code}): {r.text[:300]}')
    j = r.json()
    for k in ('access_token', 'refresh_token'):
        if j.get(k): print(f'::add-mask::{j[k]}')
    j['access_bis'] = int(time.time()) + int(j.get('expires_in', 0))
    return j


def zugang():
    t = laden()
    if t.get('access_bis', 0) - time.time() < 3 * 86400:  # 3 Tage vor Ablauf erneuern
        neu = token_anfrage({'grant_type': 'refresh_token', 'refresh_token': t['refresh_token']})
        neu.setdefault('refresh_token', t['refresh_token'])
        speichern(neu)
        print('Zugang erneuert.')
        t = neu
    return t['access_token']


def api(methode, pfad, **kw):
    r = requests.request(methode, API + pfad, headers={'Authorization': 'Bearer ' + zugang()}, timeout=60, **kw)
    if r.status_code >= 300:
        sys.exit(f'{methode} {pfad} fehlgeschlagen ({r.status_code}): {r.text[:500]}')
    return r.json()


def anmelden():
    code = os.environ.get('CODE', '').strip()
    if not code: sys.exit('Bitte den Code von thelunabalance.com/pinterest-anmeldung eintragen.')
    t = token_anfrage({'grant_type': 'authorization_code', 'code': code, 'redirect_uri': REDIRECT})
    speichern(t)
    print(f'Angemeldet. Berechtigungen: {t.get("scope")}. Zugang gültig bis {time.strftime("%d.%m.%Y", time.gmtime(t["access_bis"]))}.')
    konto()


def pinnwaende():
    return api('GET', '/boards', params={'page_size': 100}).get('items', [])


def konto():
    u = api('GET', '/user_account')
    print(f'Konto: {u.get("username")} ({u.get("account_type")}) · Umgebung: {"Sandbox" if SANDBOX else "echt"}')
    b = pinnwaende()
    print(f'{len(b)} Pinnwände:')
    for x in b: print(f'  {x["id"]}  {x["name"]}')


def test_pin():
    board = os.environ.get('BOARD_ID', '').strip()
    if not board:
        b = pinnwaende()
        if not b:  # Sandbox startet leer: eine Test-Pinnwand anlegen
            b = [api('POST', '/boards', json={'name': 'Luna Test', 'privacy': 'PUBLIC'})]
        board = b[0]['id']
    pin = api('POST', '/pins', json={
        'board_id': board,
        'title': 'Full Moon Ritual: 3 Questions for Tonight',
        'description': 'A short full moon ritual with three journal questions. Test Pin from the Luna Balance Planer.',
        'link': 'https://thelunabalance.com/full-moon?utm_source=pinterest&utm_medium=pin&utm_campaign=bild&utm_content=en-api-test-1229',
        'alt_text': 'Full moon over dark branches with the title Full Moon Ritual',
        'media_source': {'source_type': 'image_url', 'url': 'https://thelunabalance.com/images/og-image-en.jpg'},
    })
    print(f'Test-Pin angelegt: id {pin.get("id")} auf Pinnwand {board}')


{'anmelden': anmelden, 'konto': konto, 'test-pin': test_pin}[os.environ.get('AKTION', 'konto')]()
