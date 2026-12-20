"""Encryption helpers for the BB1 dashboard on GitHub.

The repository never holds readable project data:
  base/dashboard.sealed  = weekly dashboard HTML, gzip + AES-256-GCM, key wrapped with RSA-OAEP (keys/base_public.pem).
                           Anyone can seal (public key); only the workflow can open it (BASE_PRIVATE_KEY secret).
  published index.html   = dashboard + live PMS data, gzip + AES-256-GCM with a key derived from the viewer
                           passphrase (DASH_PASS secret, PBKDF2-SHA256), opened in the browser.

  python tools/bb1crypt.py seal <dashboard.html> <keys/base_public.pem> <base/dashboard.sealed>
  python tools/bb1crypt.py seal <BB1 PMS live ....json> <keys/base_public.pem> <base/live.sealed>
  python tools/bb1crypt.py site <base/dashboard.sealed> <base/live.sealed|live.json|-> <tools/loader.html> <out/index.html>
        env BASE_PRIVATE_KEY, DASH_PASS
"""
import base64, gzip, json, os, struct, sys
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

MAGIC = b'BB1S1'
OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
ITER = 310000


def seal(html_path, pub_path, out_path):
    pub = serialization.load_pem_public_key(open(pub_path, 'rb').read())
    key, iv = AESGCM.generate_key(256), os.urandom(12)
    ct = AESGCM(key).encrypt(iv, gzip.compress(open(html_path, 'rb').read(), 9), MAGIC)
    wk = pub.encrypt(key, OAEP)
    with open(out_path, 'wb') as f:
        f.write(MAGIC + struct.pack('>H', len(wk)) + wk + iv + ct)
    print('sealed', os.path.getsize(out_path), 'bytes')


def unseal(path):
    pem = os.environ.get('BASE_PRIVATE_KEY', '').encode()
    if not pem.strip():
        sys.exit('::error::BASE_PRIVATE_KEY secret is not set')
    priv = serialization.load_pem_private_key(pem, password=None)
    b = open(path, 'rb').read()
    assert b[:5] == MAGIC, 'not a sealed BB1 dashboard'
    n = struct.unpack('>H', b[5:7])[0]
    key = priv.decrypt(b[7:7 + n], OAEP)
    iv, ct = b[7 + n:19 + n], b[19 + n:]
    return gzip.decompress(AESGCM(key).decrypt(iv, ct, MAGIC)).decode('utf8')


def site(sealed, live_path, loader, out):
    pw = os.environ.get('DASH_PASS', '')
    if len(pw) < 8:
        sys.exit('::error::DASH_PASS secret missing or shorter than 8 characters')
    html = unseal(sealed)
    at = None
    if live_path != '-' and os.path.exists(live_path):
        live = unseal(live_path) if live_path.endswith('.sealed') else open(live_path, encoding='utf8').read()
        assert json.loads(live).get('source') == 'BB1 PMS live', 'not a BB1 PMS live file'
        at = json.loads(live)['at']
        assert html.count('/*__LIVE__*/null') == 1, 'dashboard has no live-data placeholder (regenerate it)'
        html = html.replace('/*__LIVE__*/null', live.replace('</', '<\\/'))
    # edit lock (user 20-Dec-26): only a salted PBKDF2 hash of the EDIT_KEY secret goes into the page; without it the page stays read-only
    ek = os.environ.get('EDIT_KEY', '')
    if ek and '/*__EDITKEY__*/null' in html:
        es = os.urandom(16)
        eh = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=es, iterations=ITER).derive(ek.encode())
        html = html.replace('/*__EDITKEY__*/null', json.dumps({'s': base64.b64encode(es).decode(), 'i': ITER, 'h': base64.b64encode(eh).decode()}), 1)
        print('edit lock: master key hash added')
    else:
        print('edit lock: no EDIT_KEY secret (or old dashboard) - page is read-only')
    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode())
    ct = AESGCM(key).encrypt(iv, gzip.compress(html.encode('utf8'), 9), None)
    enc = {'v': 1, 'iter': ITER, 'salt': base64.b64encode(salt).decode(), 'iv': base64.b64encode(iv).decode(),
           'ct': base64.b64encode(ct).decode(), 'at': at or ''}
    page = open(loader, encoding='utf8').read()
    assert page.count('/*__ENC__*/null') == 1
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    with open(out, 'w', encoding='utf8') as f:
        f.write(page.replace('/*__ENC__*/null', json.dumps(enc)))
    print('site built', os.path.getsize(out), 'bytes; live data at', at or 'none (report only)')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'seal' and len(a) == 4:
        seal(*a[1:])
    elif a and a[0] == 'site' and len(a) == 5:
        site(*a[1:])
    else:
        sys.exit(__doc__)
