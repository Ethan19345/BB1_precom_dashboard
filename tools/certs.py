"""CC-DAC / PC-DAC certificate register (user 01-Jan-27).

Source = signed scans in W:\\...\\CMS TEAM\\12. Scan Certificate\\{CC,PC} Dossier. The file name gives the status (Partial / Full), the
third signature block (PQPOC) the achieved date, the body + index of a partial certificate the ITR / punch it does not accept.
Register certs.json: {at, files:{name:size}, keys:{"CC|CPPT-xx-xx|Discipline":{s:full|partial, leak, d, f, na:[[tag,type]], pl:[[no,cat,tag,desc,by,phase]], note, chk, use}}}
  use:"sheet" = the user decided that the Google Sheet status is right for this key.

  python certs.py new <listing.json | BB1 PMS certificates ....json> <certs.json>   certificates still to read (a full one is read once, an unchanged partial never again)
  python certs.py look <out folder> <pdf> [<pdf> ...]             pictures to read: signature dates of all, whole pages of the partial ones
  python certs.py add <certs.json> <readings.json> <PMS live.json> <out.json>
        readings = [{"file","size","date":"yyyy-mm-dd","items":[[tag,type]],"partial":true and "id" (PMS files only),"handover":true,"punch":["PL012345"],"note"}]
        handover:true = the certificate accepts only the listed items; else the listed items are the exceptions
merge() is called by bb1crypt.py at every publish: the scan wins, else the Google Sheet; differences go to the Certificate Check page.
"""
import datetime, json, os, re, sys

DI = {'ELEC': 'Electrical', 'INS': 'Instrument', 'INST': 'Instrument', 'MECH': 'Mechanical', 'MEC': 'Mechanical', 'PIP': 'Piping', 'TEL': 'Telecom',
      'HVAC': 'HVAC', 'STR': 'Structure', 'SAF': 'Safety', 'ARC': 'Architecture'}

PD = {'E': 'Electrical', 'I': 'Instrument', 'M': 'Mechanical', 'P': 'Piping', 'T': 'Telecom', 'H': 'HVAC', 'S': 'Structure', 'SF': 'Safety', 'A': 'Architecture'}


def parse(n):
    """key and status from a file name; None = not a DAC certificate (CSSC, RFC, other)"""
    n = re.sub(r'\.pdf$', '', os.path.basename(n.replace('\\', '/')), flags=re.I)
    m = re.search(r'(CPPT-\d\d-\d\d)_([A-Z]+)-(CC|PC)-DAC$', n)   # file uploaded in PMS (tools/certpull.js): the status is the red PARTIAL stamp, given as "partial" in the reading
    if m and m[2] in PD: return dict(key=f'{m[3]}|{m[1]}|{PD[m[2]]}', partial=None, leak=False, name='PMS ' + m[0])
    m = re.match(r'(PC[_-])?DAC[_-](\d\d)[_-](\d\d)[_-]([A-Za-z]+)(.*)$', n)
    if not m or m[4].upper() not in DI: return None
    return dict(key=f"{'PC' if m[1] else 'CC'}|CPPT-{m[2]}-{m[3]}|{DI[m[4].upper()]}", partial=bool(re.search(r'part?ial|parital', m[5], re.I)),
                leak=bool(re.search('leak', m[5], re.I)), name=n)


def new(listing, certs):
    todo = []; same = 0
    J = json.load(open(listing, encoding='utf-8'))
    if J.get('source') == 'BB1 PMS certificates':   # list of the PMS pull: only certificates without a scan on W:, or a partial one with a new file
        for sub, disc, cert, act, fid, *_ in J['rows']:
            k = f'{cert[-6:-4]}|{sub}|{disc}'; o = certs['keys'].get(k)
            if fid and (not o or o['s'] == 'partial' and certs.get('pms', {}).get(k) != fid): todo.append({'pms': f'{sub}|{cert}', 'finish': act, 'id': fid})
            elif fid: same += 1
        print(json.dumps({'to_read': todo, 'unchanged': same}, ensure_ascii=False, indent=0)); return
    for e in J['entries']:
        if e.get('type') != 'file' or not e['name'].lower().endswith('.pdf'): continue
        q = parse(e['name'])
        if not q: continue
        k = certs['keys'].get(q['key'])
        if certs['files'].get(q['name']) == e.get('size') or (k and k['s'] == 'full' and q['partial']): same += 1; continue
        todo.append({'file': e['name'], 'size': e.get('size'), 'status': 'partial' if q['partial'] else 'full'})
    print(json.dumps({'to_read': todo, 'unchanged': same}, ensure_ascii=False, indent=0))


def look(out, pdfs):
    import pymupdf
    os.makedirs(out, exist_ok=True)
    for p in pdfs:
        q, d = parse(p), pymupdf.open(p); b = os.path.join(out, q['name'])
        g = d[0]; z = pymupdf.Matrix(2000 / g.rect.width, 2000 / g.rect.width); r = g.rect
        g.get_pixmap(matrix=z, clip=pymupdf.Rect(r.width * .15, r.height * .8, r.width, r.height)).save(b + ' dates.png')
        if q['partial'] is not False:
            for i, x in enumerate(d): x.get_pixmap(matrix=pymupdf.Matrix(1300 / x.rect.width, 1300 / x.rect.width)).save(f'{b} p{i + 1}.png')
        print(q['name'], '|', {True: 'partial', False: 'full', None: 'PMS file: read the stamp'}[q['partial']], '| pages', len(d), '| scanned', (d.metadata.get('creationDate') or '')[2:10])


def add(cf, rf, pf, out):
    C, L = json.load(open(cf, encoding='utf-8')), json.load(open(pf, encoding='utf-8')); PL = {re.sub(r'\D', '', x[1]).lstrip('0'): x for x in L['pl']}
    today = datetime.date.today().isoformat()
    for x in sorted(json.load(open(rf, encoding='utf-8')), key=lambda x: x['date']):
        q = parse(x['file']); k = q['key']; q['partial'] = bool(x['partial']) if q['partial'] is None else q['partial']; o = C['keys'].get(k); assert '2026-06-01' <= x['date'] <= today, (q['name'], x['date'])
        st, sub, disc = k.split('|'); al = {(a[2], a[5]) for a in L['itr'] if a[0] == sub and a[4] == disc and str(a[5]).endswith('-A' if st == 'CC' else '-B')}
        if x.get('id'):   # file of the PMS pull: remember its id; the same certificate as the W: scan is not entered twice
            C.setdefault('pms', {})[k] = x['id']
            if o and o['d'] == x['date'] and (o['s'] == 'partial') == q['partial']: print(q['name'], 'same certificate as', o['f']); continue
            if o and o['d'] > x['date']: print(q['name'], 'older than', o['f'], '- kept the newer one'); continue
        C['files'][q['name']] = x.get('size')
        if o and o['s'] == 'full' and q['partial']: continue
        if not q['partial']: C['keys'][k] = {'s': 'full', 'd': x['date'], 'f': q['name']}; continue
        it = {tuple(i) for i in x.get('items', [])}; bad = it - al
        if bad: print('NOT IN PMS:', q['name'], sorted(bad))
        na = ({tuple(i) for i in o['na']} if o and o.get('hand') else al) - it if x.get('handover') else it
        pl = []
        for no in x.get('punch', []):
            p = PL.get(re.sub(r'\D', '', no).lstrip('0'))
            if p: pl.append([p[1], p[3], p[2], p[4], p[5], p[7]])
            else: pl.append([no, '', '', 'Closed in PMS', '', '']); print('CLOSED IN PMS (kept):', q['name'], no)
        C['keys'][k] = {a: b for a, b in dict(s='partial', leak=int(q['leak']), d=x['date'], f=q['name'], na=sorted(na), pl=pl, note=x.get('note', ''), hand=int(bool(x.get('handover')))).items() if b or a == 'na'}
        print(q['name'], x['date'], 'not accepted', len(na), 'punch', len(pl))
    C['at'] = datetime.datetime.now().isoformat(timespec='minutes'); json.dump(C, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('register:', len(C['keys']), 'certificates,', sum(1 for v in C['keys'].values() if v['s'] == 'partial'), 'partial')


def merge(C, rows, pcs, pms):
    """rows = GSCC rows (changed in place to the certificate status and date), pcs = {key: [sheet status, date]} for PC-DAC, pms = {key: date} signed in PMS."""
    conf, pc, n = [], {}, 0
    kind = lambda t: 'full' if re.search('completed', t, re.I) else 'partial' if re.search('partial', t, re.I) else ''
    R = {f"CC|CPPT-{r[0].replace('.', '-')}|{r[1]}": r for r in rows}

    def one(k, t, d):
        """-> (status, date, source) after the rule scan > Google Sheet, and the conflict line"""
        v, g = C['keys'].get(k), kind(t); st, sub, disc = k.split('|')
        def say(c, s, dd, src): conf.append(dict(no=k, st=st + '-DAC', sub=sub[5:].replace('-', '.'), disc=disc, kind=c, gs=t, gd=d, cs=('Partial' if v['s'] == 'partial' else 'Full') if v else '', cd=v['d'] if v else '', f=v['f'] if v else '', use=src))
        if not v:
            if g: say('No certificate scan', g, d, 'Google Sheet')
            return (g, d, 'sheet') if g else None
        s = g if v.get('use') == 'sheet' and g else v['s']
        if g and g != v['s']: say('Status differs', s, v['d'], 'Google Sheet status (your decision)' if v.get('use') == 'sheet' else 'Certificate')
        elif not g: say('Not in Google Sheet', s, v['d'], 'Certificate')
        elif not re.fullmatch(r'20\d\d-\d\d-\d\d', d or ''): say('No date in Google Sheet', s, v['d'], 'Certificate')
        elif d != v['d']: say('CSSC date in Google Sheet' if re.match('CSSC', t) else 'Date differs', s, v['d'], 'Certificate date')
        if v.get('chk'): say('Date hard to read', s, v['d'], 'Certificate date')
        return s, v['d'], 'scan'
    for k, r in R.items():
        o = one(k, r[3], r[4])
        if o and o[2] == 'scan':
            n += 1; r[4] = o[1]; r[3] = ('DAC Partial Leaktest' if C['keys'][k].get('leak') else 'DAC Partial') if o[0] == 'partial' else r[3] if kind(r[3]) == 'full' else 'DAC Completed'
    for k in sorted(set(pcs) | {k for k in C['keys'] if k.startswith('PC|')} | {'PC|' + k for k in pms}):
        if k[3:].startswith('CPPT-00'): continue
        t, d = pcs.get(k, ('', '')); o = one(k, t, d)
        if o: pc[k[3:]] = [o[0].capitalize(), o[1] or pms.get(k[3:], ''), o[2]]
        elif pms.get(k[3:]):
            _, sub, disc = k.split('|')
            conf.append(dict(no=k, st='PC-DAC', sub=sub[5:].replace('-', '.'), disc=disc, kind='Signed in PMS only', gs=t, gd=d, cs='', cd='', f='', use='PMS (signed ' + pms[k[3:]] + ')'))
    O = ['Status differs', 'Not in Google Sheet', 'No certificate scan', 'Signed in PMS only', 'Date hard to read', 'Date differs', 'CSSC date in Google Sheet', 'No date in Google Sheet']
    conf.sort(key=lambda c: (O.index(c['kind']), c['st'], c['sub'], c['disc']))
    cert = {k: {a: b for a, b in v.items() if a in ('d', 'f', 'na', 'pl', 'note')} for k, v in C['keys'].items() if v['s'] == 'partial' and v.get('use') != 'sheet'}
    return pc, conf, cert, n


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'new': new(a[1], json.load(open(a[2], encoding='utf-8')))
    elif a[0] == 'look': look(a[1], a[2:])
    elif a[0] == 'add': add(*a[1:5])
