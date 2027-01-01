"""Encryption helpers for the BB1 dashboard on GitHub.

The repository never holds readable project data:
  base/dashboard.sealed  = weekly dashboard HTML, gzip + AES-256-GCM, key wrapped with RSA-OAEP (keys/base_public.pem).
                           Anyone can seal (public key); only the workflow can open it (BASE_PRIVATE_KEY secret).
  published index.html   = dashboard + live PMS data, gzip + AES-256-GCM with a key derived from the viewer
                           passphrase (DASH_PASS secret, PBKDF2-SHA256), opened in the browser.

  python tools/bb1crypt.py seal <dashboard.html> <keys/base_public.pem> <base/dashboard.sealed>
  python tools/bb1crypt.py seal <BB1 PMS live ....json> <keys/base_public.pem> <base/live.sealed>
  python tools/bb1crypt.py site <base/dashboard.sealed> <base/live.sealed|live.json|-> <tools/loader.html> <out/index.html>
        [<base/database.sealed|-> [<tools/template.html>]]
        env BASE_PRIVATE_KEY, DASH_PASS
        database.sealed (daily CPP database zip): its newest CCDAC-Walkdown snapshot gives the CC-DAC status per
        subsystem + discipline (placeholder /*__GSCC__*/null; CC-DAC Plan remark, user 22-Dec-26).
        LQP module: when base/lqp_live.sealed (daily LQP PMS pull) and base/lqp_base.sealed (zip: sched.json, issues.json,
        mdr_status.json) lie next to live.sealed, tools/lqp.py builds the LQP data at every run and it goes into the page.
        base/mdr.sealed (tools/mdrstat.py) gives the FTP returned code / IVS status of both modules.
        template.html: the page code is taken from the repo template and only the data blocks
        (DATA / CONFIG / LQPDATA) from the sealed dashboard, so page fixes go online without a new weekly build.
"""
import base64, csv, datetime, gzip, io, json, os, re, struct, sys, zipfile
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


def unseal_bytes(path):
    pem = os.environ.get('BASE_PRIVATE_KEY', '').encode()
    if not pem.strip():
        sys.exit('::error::BASE_PRIVATE_KEY secret is not set')
    priv = serialization.load_pem_private_key(pem, password=None)
    b = open(path, 'rb').read()
    assert b[:5] == MAGIC, 'not a sealed BB1 dashboard'
    n = struct.unpack('>H', b[5:7])[0]
    key = priv.decrypt(b[7:7 + n], OAEP)
    iv, ct = b[7 + n:19 + n], b[19 + n:]
    return gzip.decompress(AESGCM(key).decrypt(iv, ct, MAGIC))


def unseal(path):
    return unseal_bytes(path).decode('utf8')


def _iso(s):
    s = (s or '').strip()
    m = re.match(r'(\d{4})-(\d\d)-(\d\d)', s) or None
    if m: return f'{m[1]}-{m[2]}-{m[3]}'
    m = re.match(r'(\d{1,2})/(\d{1,2})/(\d{4})', s)
    if not m: return ''
    for mo, dd in ((m[2], m[1]), (m[1], m[2])):   # dd/mm/yyyy; 9/23/2026 can only be mm/dd/yyyy
        try: return datetime.date(int(m[3]), int(mo), int(dd)).isoformat()
        except ValueError: pass
    return ''


def gscc(db_path, certs=None, live=None):
    """CC-DAC status per subsystem + discipline from the newest CCDAC-Walkdown 'Dossier Submission Register' snapshot."""
    z = zipfile.ZipFile(io.BytesIO(unseal_bytes(db_path)))
    names = [n for n in z.namelist() if re.search(r'CCDAC-Walkdown/(\d{8})/Dossier Submission Register\.csv$', n.replace('\\', '/'))]
    if not names: print('database: no CCDAC-Walkdown snapshot'); return None
    n = max(names, key=lambda n: re.search(r'/(\d{8})/', n.replace('\\', '/'))[1])
    day = re.search(r'/(\d{8})/', n.replace('\\', '/'))[1]
    rows = list(csv.reader(io.StringIO(z.read(n).decode('utf-8-sig'))))
    hi = next(i for i, r in enumerate(rows) if r and r[0].strip() == 'Subsystem')
    h = [c.strip() for c in rows[hi]]
    ix = lambda name, start=0: next((i for i in range(start, len(h)) if h[i] == name), None)
    cs = next((ix(x) for x in ('CC Dossier Status', 'DAC Completed', 'CSSC Completed') if ix(x) is not None), None)
    sd, wd = ix('Discipline'), ix('Status WalkDown')
    ac = ix('Actual Finish Date', cs or 0)
    wdd, fc = ix('WalkDown Date'), ix('Forest cast Walkdown')   # plan to walk down (user 30-Dec-26: Current CC-DAC plan = this + 3 days, else N02)
    out = []
    g = lambda r, i: r[i].strip() if i is not None and i < len(r) else ''
    for r in rows[hi + 1:]:
        s = g(r, 0)
        if not re.fullmatch(r'\d{1,2}\.\d{1,2}', s): continue
        a, b = s.split('.'); s = f'{int(a):02d}.{b.ljust(2, "0")}'
        out.append([s, g(r, sd), g(r, wd), g(r, cs), _iso(g(r, ac)), _iso(g(r, wdd)) or _iso(g(r, fc))])
    pc = {}; c0 = ix('PC Dossier Status')   # PC-DAC status and date of the same sheet (user 01-Jan-27)
    if c0 is not None:
        pd_ = ix('Actual Finish Date', c0)
        for r in rows[hi + 1:]:
            m = re.fullmatch(r'(\d{1,2})\.(\d{1,2})', g(r, 0))
            if m and g(r, c0): pc[f"PC|CPPT-{int(m[1]):02d}-{m[2].ljust(2, '0')}|{g(r, sd)}"] = (g(r, c0), _iso(g(r, pd_)))
    print('database: CC-DAC status of', len(out), 'rows from the', day, 'Google Sheet snapshot')
    sg = [r for r in out if re.search(r'Completed|Partial', r[3], re.I)]; nd = sum(1 for r in sg if r[4])
    if len(sg) > 50 and nd < len(sg) / 2:   # 30-Dec-26: the 07:15 copy caught the sheet while most dates were missing
        print('::warning::CC-DAC Google Sheet snapshot looks incomplete: only', nd, 'of', len(sg), 'signed rows have an Actual Finish Date - plan dates not taken from it, take a new snapshot')
        out = [r[:5] for r in out]
    res = {'date': day, 'rows': out}
    if certs:   # signed certificate scans win over the sheet (tools/certs.py)
        import certs as CE
        pms = {c[0] + '|' + c[1]: str(c[3])[:10] for c in (live or {}).get('ct', []) if str(c[2]).endswith('PC-DAC') and c[3]}
        res['pc'], res['conf'], res['cert'], n = CE.merge(certs, out, pc, pms); res['cat'] = certs['at'][:10]
        print('certificates: register of', res['cat'], '-', n, 'CC-DAC and', sum(v[2] == 'scan' for v in res['pc'].values()), 'PC-DAC from scans,', len(res['cert']), 'partial,', len(res['conf']), 'differences with the Google Sheet')
    return res


def _span(html, marker):
    i = html.index(marker) + len(marker)
    if html.startswith('null', i): return i, i + 4
    if html.startswith('/*__', i): return i, html.index('*/null', i) + 6   # placeholder never filled
    _, j = json.JSONDecoder().raw_decode(html, i)
    return i, j


def retemplate(html, tpl_path):
    """page code from tools/template.html, data blocks from the sealed dashboard."""
    tpl = open(tpl_path, encoding='utf8').read()
    for marker, ph in (('const DATA=', '/*__DATA__*/null'), ('const LQPDATA=', '/*__LQP__*/null'), ('const CONFIG=', '/*__CONFIG__*/null')):
        assert tpl.count(ph) == 1, 'template placeholder missing: ' + ph
        if marker not in html: continue
        i, j = _span(html, marker)
        tpl = tpl.replace(ph, html[i:j], 1)
    print('page code from', tpl_path)
    return tpl


def mdr_ftp(html, m):
    """CPP FTP rows: returned code / IVS status from the newest register (same fields as dash.py)."""
    i, k = _span(html, 'const DATA='); D = json.loads(html[i:k])
    if (D['meta'].get('mdr_cut') or '') > m['cut']: return html   # weekly dashboard built from a newer register
    n = 0
    for f in D['ftp']:
        if f.get('code') not in m['md']: continue
        f['rcode'], iv = m['md'][f['code']]; f['ivs'] = iv; n += 1
        f['pqc'] = 'Code 1' if 'Code 1' in f['rcode'] else 'Not Code 1'
        f['ivsq'] = 'Comments' if iv == 'Comments' else 'No comment' if iv in ('No comment', 'Approved') else 'Under review' if iv.startswith('Under review') else 'Not sent'
    D['meta']['mdr_cut'] = m['cut']
    print('FTP document status: register cut-off', m['cut'], '-', n, 'of', len(D['ftp']), 'CPP FTPs matched')
    return html[:i] + json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + html[k:]


def lqp_data(live, base, mdr=None, fh=None):
    """LQP module data (tools/lqp.py) from the sealed daily LQP PMS file + the sealed schedule / issues / MDR status zip."""
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as t:
        with open(t + '/pms.json', 'wb') as f: f.write(unseal_bytes(live))
        with open(t + '/pms.json', encoding='utf8') as f: j = json.load(f)
        assert j.get('source') == 'BB1 PMS live' and j.get('module') == 'LQP', 'not an LQP PMS file'
        z = zipfile.ZipFile(io.BytesIO(unseal_bytes(base)))
        for n in ('sched.json', 'issues.json', 'mdr_status.json'):
            with open(f'{t}/{n}', 'wb') as f: f.write(z.read(n))
        if mdr and mdr['cut'] >= (json.load(open(t + '/mdr_status.json', encoding='utf8')).get('cut') or ''):
            with open(t + '/mdr_status.json', 'w', encoding='utf8') as f: json.dump(mdr, f)
        with open(t + '/fh.json', 'w', encoding='utf8') as f: json.dump(fh or {}, f)
        # output captured: the run log is public, never show figures or messages with data
        rv, ra = os.path.join(os.path.dirname(live) or '.', 'lqp_rev.sealed'), []   # revised plan from the LQP KPI Google Sheet (tools/lqprev.py)
        if os.path.exists(rv):
            g = json.loads(unseal_bytes(rv)); ra = [f'--rev={t}/rev.json']
            with open(t + '/rev.json', 'w', encoding='utf8') as f: json.dump(g, f)
            print('LQP revised plan of', g['at'], '-', len(g['cc']), 'CC-DAC,', len(g['pc']), 'PC-DAC,', len(g['ftp']), 'FTP')
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lqp.py'), t + '/pms.json', t + '/sched.json',
                            t + '/issues.json', t + '/out.json', f'--mdr={t}/mdr_status.json', f'--fh={t}/fh.json'] + ra, capture_output=True)
        if r.returncode: raise RuntimeError('lqp.py failed')
        print('LQP data built from the PMS pull of', j['at'])
        return open(t + '/out.json', encoding='utf8').read().replace('</', '<\\/')


def plweek(live_path):
    """open punch at the start of the published week = the uploaded PMS file (git history) nearest to Monday 00:00 (UTC+7)"""
    import subprocess, datetime as dt
    git = lambda *a: subprocess.run(['git', *a], check=True, capture_output=True).stdout
    t = lambda s: dt.datetime.fromisoformat(s.strip().replace('Z', '+00:00')) + dt.timedelta(hours=7)
    af = live_path.replace('.sealed', '.at'); now = t(open(af).read()); d = now.date() - dt.timedelta(days=now.weekday())
    mon = dt.datetime.combine(d, dt.time(), now.tzinfo); best = None
    for c in git('log', '--format=%H', '--', af).decode().split():
        a = t(git('show', c + ':' + af).decode())
        if best is None or abs(a - mon) < abs(best[0] - mon): best = (a, c)
        if a < mon - dt.timedelta(days=4): break
    if not best or abs(best[0] - mon) > dt.timedelta(days=2): return None
    tmp = live_path + '.wk'
    try:
        open(tmp, 'wb').write(git('show', best[1] + ':' + live_path)); L = json.loads(unseal(tmp))
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    o = {}
    for a in L['pl']: o.setdefault('|'.join(str(x or '') for x in (a[0], str(a[3] or '').upper(), a[7], a[5])), []).append(re.sub(r'^PL0*', '', str(a[1])))
    print('punch list at the start of the week: PMS file of', L['at'], '-', len(L['pl']), 'open')
    return {'at': L['at'], 'ws': d.isoformat(), 'open': o}


def site(sealed, live_path, loader, out, db_path='-', tpl_path=None):
    pw = os.environ.get('DASH_PASS', '')
    if len(pw) < 8:
        sys.exit('::error::DASH_PASS secret missing or shorter than 8 characters')
    html = unseal(sealed)
    if tpl_path and os.path.exists(tpl_path):
        try:
            html = retemplate(html, tpl_path)
        except Exception as e:   # keep the sealed page as it is
            print('::warning::repo template not used:', type(e).__name__, e)
    b_ = os.path.dirname(sealed) or '.'
    pf = os.path.join(b_, 'priority.sealed')   # priority packages {discipline: [subsystem]} for the CC-DAC Plan remark
    if os.path.exists(pf):
        try:
            i, k = _span(html, 'const DATA='); D = json.loads(html[i:k]); D['priority'] = json.loads(unseal(pf))
            html = html[:i] + json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + html[k:]
        except Exception as e:
            print('::warning::priority list not added:', type(e).__name__)
    se = os.path.join(b_, 'edits.sealed')   # saved dashboard edits for every viewer (tools/mergeedits.py)
    if os.path.exists(se) and '/*__SHEDIT__*/null' in html:
        try:
            g = json.loads(unseal(se)); assert isinstance(g['edits'], list)
            html = html.replace('/*__SHEDIT__*/null', json.dumps(g, ensure_ascii=False).replace('</', '<\\/'), 1)
            print('shared edits:', len(g['edits']), 'newest', g['at'])
        except Exception as e:
            print('::warning::shared edits not added:', type(e).__name__)
    lt = os.path.join(b_, 'leaktest.sealed')   # Leak Test page: Google Sheet progress / issues (tools/leaktest.py)
    if os.path.exists(lt) and '/*__LTGS__*/null' in html:
        try:
            g = json.loads(unseal(lt)); assert g['rows']
            html = html.replace('/*__LTGS__*/null', json.dumps(g, ensure_ascii=False).replace('</', '<\\/'), 1)
            print('leak test sheet of', g['date'], '-', len(g['rows']), 'test packs')
        except Exception as e:
            print('::warning::leak test sheet not added:', type(e).__name__)
    sy = os.path.join(b_, 'systems.sealed')   # official system names (PMS certificate overview) for the report
    if os.path.exists(sy) and '/*__SYSN__*/null' in html:
        try:
            html = html.replace('/*__SYSN__*/null', json.dumps(json.loads(unseal(sy)), ensure_ascii=False).replace('</', '<\\/'), 1)
        except Exception as e:
            print('::warning::system names not added:', type(e).__name__)
    if live_path.endswith('.sealed') and '/*__PLWK__*/null' in html:
        try:
            g = plweek(live_path)
            if g: html = html.replace('/*__PLWK__*/null', json.dumps(g, separators=(',', ':')).replace('</', '<\\/'), 1)
            else: print('::warning::no PMS file near the start of the week: punch closed this week not shown')
        except Exception as e:
            print('::warning::punch closed this week not added:', type(e).__name__)
    fh, ff = None, os.path.join(b_, 'ftphist.sealed')   # FTP progress per day (tools/ftphist.py) for the actual FTP line of the rundown
    if os.path.exists(ff):
        try:
            fh = json.loads(unseal(ff)); html = html.replace('/*__FHIST__*/null', json.dumps({'CPP': fh.get('CPP') or {}}, separators=(',', ':')).replace('</', '<\\/'), 1)
            print('FTP history:', len(fh.get('CPP') or {}), 'CPP days,', len(fh.get('LQP') or {}), 'LQP days')
        except Exception as e:
            print('::warning::FTP history not added:', type(e).__name__)
    mdr = None
    if os.path.exists(os.path.join(b_, 'mdr.sealed')):
        try:
            mdr = json.loads(unseal(os.path.join(b_, 'mdr.sealed'))); html = mdr_ftp(html, mdr)
        except Exception as e:
            print('::warning::FTP document status not updated:', type(e).__name__)
    ll, lb = os.path.join(b_, 'lqp_live.sealed'), os.path.join(b_, 'lqp_base.sealed')
    if os.path.exists(ll) and os.path.exists(lb):
        try:
            d = lqp_data(ll, lb, mdr, fh); i, k = _span(html, 'const LQPDATA='); html = html[:i] + d + html[k:]
        except Exception as e:   # the CPP page must still go online
            print('::warning::LQP module not updated:', type(e).__name__)
    cp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'certpull.js')
    if '/*__CPULL__*/null' in html and os.path.exists(cp):   # bookmark of the certificate pull
        js = open(cp, encoding='utf8').read(); html = html.replace('/*__CPULL__*/null', json.dumps(js[js.index('async function'):].strip(), ensure_ascii=False).replace('</', '<\\/'), 1)
    if db_path not in ('-', '') and os.path.exists(db_path) and '/*__GSCC__*/null' in html:
        try:
            cf = os.path.join(b_, 'certs.sealed'); lv = None
            if os.path.exists(cf) and live_path != '-' and os.path.exists(live_path): lv = json.loads(unseal(live_path) if live_path.endswith('.sealed') else open(live_path, encoding='utf8').read())
            g = gscc(db_path, json.loads(unseal(cf)) if os.path.exists(cf) else None, lv)
            if g: html = html.replace('/*__GSCC__*/null', json.dumps(g, ensure_ascii=False).replace('</', '<\\/'), 1)
        except Exception as e:   # a bad snapshot must not stop the page
            print('::warning::CC-DAC Google Sheet status not added:', type(e).__name__, e)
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
        # comments backup in the Google Sheet (tools/sheetstore.gs, user 31-Dec-26): base/store.sealed = {"url": web app}; random keys derived from the private key; the write key only opens with the Master key
        so = os.path.join(b_, 'store.sealed')
        if '/*__SYNC__*/null' in html and os.path.exists(so):
            try:
                import hashlib, hmac, urllib.request
                url = json.loads(unseal(so))['url']
                d = lambda n: hmac.new(os.environ['BASE_PRIVATE_KEY'].strip().encode(), b'bb1-sync-' + n, hashlib.sha256).digest()
                r, w, ws, wi = d(b'read').hex(), d(b'write').hex(), os.urandom(16), os.urandom(12)
                wk = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=ws, iterations=ITER).derive(ek.encode())
                b6 = lambda x: base64.b64encode(x).decode()
                html = html.replace('/*__SYNC__*/null', json.dumps({'u': url, 'r': r, 'w': {
                    's': b6(ws), 'i': ITER, 'iv': b6(wi), 'ct': b6(AESGCM(wk).encrypt(wi, w.encode(), None))}}), 1)
                h = lambda x: hashlib.sha256(x.encode()).hexdigest()
                try:
                    q = urllib.request.Request(url, data=json.dumps({'op': 'init', 'RH': h(r), 'WH': h(w)}).encode(), headers={'Content-Type': 'text/plain'})
                    a = json.load(urllib.request.urlopen(q, timeout=60))
                    if a.get('ok'): print('comments backup (Google Sheet): connected, last backup', (a.get('last') or {}).get('at', 'none yet'))
                    else: print('::warning::comments backup (Google Sheet): the sheet is linked to other keys')
                except Exception as e:
                    print('::warning::comments backup (Google Sheet) does not answer:', getattr(e, 'code', type(e).__name__))
            except Exception as e:
                print('::warning::comments backup (Google Sheet) not added:', type(e).__name__)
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
    elif a and a[0] == 'site' and 5 <= len(a) <= 7:
        site(*a[1:])
    else:
        sys.exit(__doc__)
