"""BB1 LQP module data for the weekly dashboard (user 20-Dec-26).

Builds the LQP datasets from
  * the LQP PMS bookmark file (BB1 LQP PMS live <ts>.json = LQ MODULE + LQ UTILITY, temporary 00 systems excluded)
  * the LQP Precom / Commissioning schedule (sched.json, read from the L01 18-Nov-26 PDF by lqpsched.py)
  * LQP highlights (issues.json: schedule milestones + issues from the LQ commissioning daily report)
Output: JSON {data, cfg} that dash.py embeds as LQPDATA. Pages / tiles not yet built for LQP show "Under development".

Rules (LQP, no weekly report yet):
  - plan dates come from the LQP schedule only, never from PMS (user 24-Dec-26; sched.json built by lqpsched.py):
    Pre-Com Plan start / finish = 'Pre-commissioning ...' line of the subsystem (ITR-B plan date = its finish),
    ITR-A plan date = 'Construction Completion ...' finish, CC-DAC Target date = 'Walk-down for ... - CSSC Acceptance',
    FTP Plan start / finish = the 'Commissioning for <system>' line(s) of the FTP (FTPCOMM)
  - Pre-Com weekly plan per subsystem + discipline = the CPP report rule (Pre-Com Plan K/O/Q): ITR-B not done before the week,
    spread evenly from Plan start to Plan finish; all of it when the finish has passed
  - revised plan (user 28-Dec-26, --rev=<rev.json> from lqprev.py): the revised start / finish of the package (CC-DAC, PC-DAC) or FTP replaces the
    schedule date in every KPI, status, band, backlog and the skyline; blank = schedule. The rundown plan lines stay on the schedule (as CPP on N02)
  - all subcontractors (VSP / POS) count; week = Mon-Sun containing the PMS data date
usage: python lqp.py <BB1 LQP PMS live .json> <sched.json> <issues.json> <out.json> [--mdr=<Project MDR .xlsb | lqp mdr status .json>] [--mdrout=<lqp mdr status .json>]
PMS facility = LQ TOPSIDE (group of facility codes LQ MODULE + LQ UTILITY)
"""
import sys, json, re, collections, datetime as dt

MDRF = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--mdr=')), None)   # Project MDR .xlsb (LQ FTP returned code / IVS status)
MDROUT = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--mdrout=')), None)
FHF = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--fh=')), None)   # FTP progress history (ftphist.py) for the actual FTP rundown line
REVF = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--rev=')), None)   # revised plan (lqprev.py)
REV = json.load(open(REVF, encoding='utf8')) if REVF else {}
rev = lambda g, k: REV.get(g, {}).get(k) or ['', '']
sys.argv = [a for a in sys.argv if not a.startswith(('--mdr', '--fh=', '--rev='))]
pms, sched, iss = (json.load(open(p, encoding='utf8')) for p in sys.argv[1:4])
OUT = sys.argv[4]
S = sched['subs']
SCH_DATE = re.sub(r'^L\d+\s*', '', sched.get('rev', ''))   # schedule date only (no revision label, user 24-Dec-26)
d10 = lambda v: str(v)[:10] if v else ''
AT = dt.datetime.fromisoformat(pms['at'].replace('Z', '+00:00')) + dt.timedelta(hours=7)
DD = AT.date()
WS = DD - dt.timedelta(days=DD.weekday()); WE = WS + dt.timedelta(days=6); NS, NE = WS + dt.timedelta(days=7), WS + dt.timedelta(days=13)
iso = lambda d: d.isoformat() if d else ''
inw = lambda s, a, b: bool(s) and iso(a) <= s <= iso(b)
DCODE = {'Electrical': 'ELE', 'Instrument': 'INS', 'Mechanical': 'MEC', 'Piping': 'PIP', 'Telecom': 'TEL', 'HVAC': 'HVAC', 'Safety': 'SAF', 'Structure': 'STR', 'Architecture': 'ARC'}
CERTD = {'E': 'Electrical', 'I': 'Instrument', 'M': 'Mechanical', 'P': 'Piping', 'T': 'Telecom', 'H': 'HVAC', 'SF': 'Safety', 'S': 'Structure', 'A': 'Architecture'}


def pcat(ph):
    p = str(ph or '').upper()
    if 'OSD' in p or 'FAT' in p: return 'MDR punch'
    if re.search(r'(^|-)PC(OM)?(-|$)', p): return 'Precom punch'
    if re.search(r'(^|-)(CC|CON)(-|$)', p): return 'Construction punch'
    return 'Other punch'


IT = [dict(sub=r[0], sd=r[1] or '', tag=r[2], td=r[3] or '', disc=r[4] or '', type=r[5] or '', c=d10(r[6]), p=d10(r[7]), sc=r[8] or '') for r in pms['itr']]
SD = {}
for x in IT: SD.setdefault(x['sub'], x['sd'])
for x in IT:   # p = schedule date (rundown plan line), e = date the KPIs use
    x['p'] = S.get(x['sub'], {}).get('pc_f' if x['type'].endswith('-B') else 'cc_f', '')
    x['e'] = rev('pc', x['sub'] + '|' + x['disc'])[1] or x['p'] if x['type'].endswith('-B') else x['p']
PL = [dict(sub=r[0], no=r[1], tag=r[2], cat=str(r[3] or '').upper(), desc=r[4] or '', by=r[5] or '', disc=r[6] or '', phase=r[7] or '', due=d10(r[8])) for r in pms['pl']]
for x in PL: x['pcat'] = pcat(x['phase'])
PLS = collections.defaultdict(lambda: [0, 0])
for k, v in pms.get('pls', {}).items():
    PLS[tuple(k.split('|'))] = v
CT = [dict(sub=r[0], disc=r[1] or '', name=r[2], a=d10(r[3]), pl=d10(r[4])) for r in pms['ct']]
for c in CT:
    m = re.match(r'^([A-Z]+)-(CC|PC)-DAC$', c['name'])
    if m and not c['disc']: c['disc'] = CERTD.get(m.group(1), '')
    c['pl'] = S.get(c['sub'], {}).get('wd', '') if m and m.group(2) == 'CC' else S.get(c['sub'], {}).get('pc_f', '') if m else ''
    c['rv'] = rev(m.group(2).lower(), c['sub'] + '|' + c['disc']) if m else ['', '']; c['e'] = c['rv'][1] or c['pl']
CCD = {(c['sub'], c['disc']): c for c in CT if c['name'].endswith('CC-DAC')}
PCD = {(c['sub'], c['disc']): c for c in CT if c['name'].endswith('PC-DAC')}
grp = lambda L, f: (lambda g: [g[f(x)].append(x) for x in L] and g or g)(collections.defaultdict(list))
IB = grp([x for x in IT if x['type'].endswith('-B')], lambda x: (x['sub'], x['disc']))
IA = grp([x for x in IT if x['type'].endswith('-A')], lambda x: (x['sub'], x['disc']))
PK = grp(PL, lambda x: (x['sub'], x['disc']))
B = [x for x in IT if x['type'].endswith('-B')]; A = [x for x in IT if x['type'].endswith('-A')]

# ---------------- KPI cards ----------------
K = {}
K['itrb_t'] = sum(1 for x in B if inw(x['p'], WS, WE)); K['itrb_a'] = sum(1 for x in B if inw(x['c'], WS, WE))
K['itrb_next'] = sum(1 for x in B if not x['c'] and inw(x['p'], NS, NE))
K['itrb_tot'] = len(B); K['itrb_rem'] = sum(1 for x in B if not x['c']); K['itrb_pct'] = (K['itrb_tot'] - K['itrb_rem']) / K['itrb_tot'] if B else 0
K['itra_t'] = sum(1 for x in A if inw(x['p'], WS, WE)); K['itra_a'] = sum(1 for x in A if inw(x['c'], WS, WE))
K['itra_tot'] = len(A); K['itra_rem'] = sum(1 for x in A if not x['c']); K['itra_pct'] = (K['itra_tot'] - K['itra_rem']) / K['itra_tot'] if A else 0
ccs = [c for c in CT if c['name'].endswith('CC-DAC')]; pcs = [c for c in CT if c['name'].endswith('PC-DAC')]
K['cc_t'] = sum(1 for c in ccs if inw(c['e'], WS, WE)); K['cc_a'] = sum(1 for c in ccs if inw(c['a'], WS, WE))
K['cc_next'] = sum(1 for c in ccs if not c['a'] and inw(c['e'], NS, NE))
K['cc_keys'] = len(ccs); K['cc_signed'] = sum(1 for c in ccs if c['a'])
K['cc_full'] = sum(1 for c in ccs if c['a'] and not any(not x['c'] for x in IA.get((c['sub'], c['disc']), [])))
K['cc_partial'] = K['cc_signed'] - K['cc_full']
K['pc_t'] = len(pcs); K['pc_a'] = sum(1 for c in pcs if c['a']); K['pc_pct'] = K['pc_a'] / K['pc_t'] if pcs else 0
pf = 0
for c in pcs:
    if c['a']:
        b = IB.get((c['sub'], c['disc']), [])
        if b and all(x['c'] and x['c'] <= c['a'] for x in b) and not any(x['cat'] in 'AB' for x in PK.get((c['sub'], c['disc']), [])): pf += 1
K['pc_full'] = pf; K['pc_partial'] = K['pc_a'] - pf
for n, key in (('CSSC', 'cssc'), ('RFC', 'rfc')):
    cs = [c for c in CT if c['name'] == n]; K[key + '_t'] = len(cs); K[key + '_a'] = sum(1 for c in cs if c['a']); K[key + '_pct'] = K[key + '_a'] / len(cs) if cs else 0
K['punch_a'] = sum(1 for x in PL if x['cat'] == 'A'); K['punch_b'] = sum(1 for x in PL if x['cat'] == 'B')

# ---------------- weekly history (sparklines) ----------------
weeks = [WE - dt.timedelta(days=7 * i) for i in range(9, -1, -1)]
hist = dict(weeks=[iso(w) for w in weeks],
            itrb=[sum(1 for x in B if inw(x['c'], w - dt.timedelta(days=6), w)) for w in weeks],
            cc=[sum(1 for c in ccs if inw(c['a'], w - dt.timedelta(days=6), w)) for w in weeks])

# ---------------- Pre-Com Monitor rows (active keys) ----------------
def ccstat(k):
    c = CCD.get(k)
    if not c: return 'No DAC'
    if not c['a']: return 'Not Completed'
    return 'Completed' if not any(not x['c'] for x in IA.get(k, [])) else 'Partial'

def wkplan(L, M, pre, st, fin):
    """CPP report Pre-Com Plan weekly plan / next week (template applyRev): ITR-B not done before the week spread over Plan start..finish."""
    if not L or not fin: return 0, 0
    n = lambda d: dt.date.fromisoformat(d).toordinal(); ws, f = WS.toordinal(), n(fin); base = L - pre
    if not st: return (base if f <= ws + 6 else 0), (M if f <= ws + 13 else 0)
    s2 = min(n(st), f); ceil = lambda v: int(-(-v // 1)) if v > 0 else 0
    wk = base if f < ws else ceil(base * max(0, min(ws + 6, f) - max(ws, s2) + 1) / (f - max(ws, s2) + 1) - 1e-9)
    nx = M if f < ws + 7 else ceil(M * max(0, min(ws + 13, f) - max(ws + 7, s2) + 1) / (f - max(ws + 7, s2) + 1) - 1e-9)
    return wk, nx


precom, itrb_kpi = [], []
for k, b in sorted(IB.items()):
    sub, disc = k; pc = PCD.get(k)
    tot = len(b); rem = sum(1 for x in b if not x['c'])
    n2s, n2c = S.get(sub, {}).get('pc_s', ''), S.get(sub, {}).get('pc_f', ''); rs, rf = rev('pc', sub + '|' + disc)
    ps, plan = rs or n2s, rf or n2c
    pre = sum(1 for x in b if x['c'] and x['c'] < iso(WS)); act = sum(1 for x in b if inw(x['c'], WS, WE))
    wk, nxt = wkplan(tot, rem, pre, ps, plan)
    var = 'Completed' if rem == 0 else 'No plan date' if not plan else 'Not yet' if ps and ps > iso(WE) else 'Delay' if plan < iso(WS) else 'In progress'
    pa = sum(1 for x in PK.get(k, []) if x['cat'] == 'A'); pb = sum(1 for x in PK.get(k, []) if x['cat'] == 'B')
    last = max((x['c'] for x in b if x['c']), default='')
    if pc and pc['a']: st = 'Full' if rem == 0 and last <= pc['a'] and pa + pb == 0 else 'Partial'
    elif rem == 0 and pa + pb == 0: st = 'Ready'
    else: st = 'Not signed'
    why = ([f'{rem} ITR-B open'] if rem else (['last ITR-B completed after the PC-DAC date'] if pc and pc['a'] and last > pc['a'] else [])) + ([f'{pa} punch A open'] if pa else []) + ([f'{pb} punch B open'] if pb else [])
    subc = ' / '.join(s for s, _ in collections.Counter(x['sc'] for x in b if x['sc']).most_common())
    listed = 'PC-DAC signed' if pc and pc['a'] else ('Active (plan / next week / delay)' if wk or nxt or act or var == 'Delay' else 'Outside plan window')
    if listed:
        precom.append(dict(sub=sub, desc=SD.get(sub, ''), disc=disc, cc=ccstat(k), var=var, n2s=n2s, n2c=n2c, rvs=rs, rvc=rf, pre=pre, tot=tot, rem=rem, wk=wk, act=act, nxt=nxt, conc='', pic='', subc=subc,
                           short=max(0, wk - act), listed=listed, pcdac=st, pcdac_date=pc['a'] if pc else '',
                           pcdac_note=(f"PC-DAC signed {pc['a']}" if pc and pc['a'] else 'PC-DAC not signed') + (' – ' + ', '.join(why) if why else '')))
    if True:   # every package, so every discipline shows on the tile (0 when nothing planned)
        itrb_kpi.append(dict(sub=sub, disc=disc, subc=subc.split(' / ')[0] if subc else '', wk=wk, act=act, short=max(0, wk - act), nxt=nxt,
                             ccs={'Completed': 'Full CC-DAC', 'Partial': 'Partial CC-DAC'}.get(ccstat(k), '')))
# ITR-B weekly plan KPI by subsystem + discipline package (user 20-Dec-26): package weekly plan = its open ITR-B planned this week or overdue,
# + ITR-B done this week that were planned this week; card, discipline tile, Precom Analysis and Precom Summary all use this one rule
K['itrb_t'] = sum(r['wk'] for r in itrb_kpi); K['itrb_a'] = sum(r['act'] for r in itrb_kpi); K['itrb_next'] = sum(r['nxt'] for r in itrb_kpi)
K['itrb_pk'] = sum(1 for r in itrb_kpi if r['wk']); K['itrb_pk_done'] = sum(1 for r in itrb_kpi if r['wk'] and r['act'] >= r['wk'])
precom.sort(key=lambda r: (r['listed'] != 'Active (plan / next week / delay)', r['rvc'] or r['n2c'] or '9999', r['sub'], r['disc']))
# Precom Analysis pies (same rules as CPP; plan = schedule pre-commissioning finish since LQP has no revised plan yet)
precom_pie = []
for r in itrb_kpi:
    base = dict(sub=r['sub'], disc=r['disc'], subc=r['subc'])
    ccl = {'Full CC-DAC': 'Open – Full CC-DAC', 'Partial CC-DAC': 'Open – Partial CC-DAC'}.get(r['ccs'], 'Open – no CC-DAC')
    for pie, cat, v in (('In week', 'Done – as plan', min(r['act'], r['wk'])), ('In week', 'Done – outside plan', max(0, r['act'] - r['wk'])),
                        ('In week', ccl, r['short']), ('Next week', ccl, r['nxt'])):
        if v: precom_pie.append(dict(base, pie=pie, cat=cat, v=v))
by_disc = []
for d in sorted({x['disc'] for x in B}):
    x = [y for y in B if y['disc'] == d]; ks = {(y['sub'], y['disc']) for y in x}
    by_disc.append(dict(disc=d, packages=len(ks), tot=len(x), rem=sum(1 for y in x if not y['c']), pct=sum(1 for y in x if y['c']) / len(x),
                        wk=sum(r['wk'] for r in itrb_kpi if r['disc'] == d), act=sum(1 for y in x if inw(y['c'], WS, WE)), nxt=sum(r['nxt'] for r in itrb_kpi if r['disc'] == d)))

# ---------------- CC-DAC Plan rows: every certificate not signed (page shows up to next Sunday first), or signed this week ----------------
cc = []
for k, c in sorted(CCD.items()):
    sub, disc = k
    plan = c['e']   # revised finish, else Target date = schedule CSSC walk-down
    if c['a'] and not inw(c['a'], WS, WE): continue
    oa = [x for x in IA.get(k, []) if not x['c']]; pa = [x for x in PK.get(k, []) if x['cat'] == 'A']
    band = 'Signed this week' if c['a'] else 'No plan date' if not plan else 'Backlog' if plan < iso(WS) else 'This week' if plan <= iso(WE) else 'Next week' if plan <= iso(NE) else 'Later'
    ty = collections.Counter(x['type'] for x in oa)
    fd = lambda x: dt.date.fromisoformat(x).strftime('%d-%b-%y')
    remark = ('Signed ' + fd(c['a']) + '. ' if c['a'] else '') + (('Remaining ' + ', '.join(f'{n} {t}' for t, n in sorted(ty.items())) + '. ') if oa else '') + (f'{len(pa)} Punch A to close.' if pa else '') + ('' if oa or pa or c['a'] else 'WD Ready')
    cc.append(dict(sub=sub, desc=SD.get(sub, ''), disc=disc, itra=len(oa), pla=len(pa), n02='', wd=c['pl'], plan=plan, rvs=c['rv'][0], rvc=c['rv'][1],
                   band=band, listed='Signed this week' if c['a'] else 'Plan (backlog / this / next week)' if plan and plan <= iso(NE) else 'Planned after next week' if plan else 'No plan date', act=c['a'], remark=remark.strip(), pqc='', pic='',
                   subc=' / '.join(s for s, _ in collections.Counter(x['sc'] for x in IA.get(k, []) if x['sc']).most_common())))
cc.sort(key=lambda r: (r['plan'] or '9999', r['sub'], r['disc']))

# ---------------- pop-up lists ----------------
pck = {(r['sub'], r['disc']) for r in precom}; cck = {(r['sub'], r['disc']) for r in cc}
it_row = lambda x: dict(sub=x['sub'], disc=x['disc'], tag=x['tag'], type=x['type'], desc=x['td'], subc=x['sc'])
pun = lambda x: dict(sub=x['sub'], disc=x['disc'], pcat=x['pcat'], phase=x['phase'], cat=x['cat'], no=x['no'], tag=x['tag'], desc=x['desc'], by=x['by'], due=x['due'])

# ---------------- PC Skyline ----------------
sky = []
for k, b in IB.items():
    sub, disc = k; pc = PCD.get(k)
    rf = rev('pc', sub + '|' + disc)[1]; dd = rf or S.get(sub, {}).get('pc_f', '')
    src = 'Revised finish' if rf else 'LQP schedule (pre-commissioning finish)' if dd else 'No date in the LQP schedule'
    done = [x['c'] for x in b if x['c']]; op = len(b) - len(done); last = max(done, default='')
    ao, at_ = PLS[(sub, disc, 'A')]; bo, bt = PLS[(sub, disc, 'B')]
    sig = pc['a'] if pc else ''
    if sig: st = 'Full' if op == 0 and (not last or last <= sig) and ao + bo == 0 else 'Partial'
    elif op == 0 and ao + bo == 0: st = 'Ready for DAC'
    elif dd and dd < iso(DD): st = 'Delay'
    else: st = 'Not yet'
    d0 = dt.date.fromisoformat(dd) if dd else None
    sky.append(dict(sub=sub, disc=disc, code=('M' if sub.startswith('CLQM') else 'U') + '-' + sub[5:].replace('-', '.') + '.' + DCODE.get(disc, disc[:3].upper()), desc=SD.get(sub, ''), date=dd,
                    week=iso(d0 + dt.timedelta(days=6 - d0.weekday())) if d0 else '', src=src, tot=len(b), done=len(done), ao=ao, at=at_, bo=bo, bt=bt, st=st,
                    pcdac=sig, has_cert=bool(pc), subc=' / '.join(s for s, _ in collections.Counter(x['sc'] for x in b if x['sc']).most_common()),
                    late=[f"{x['tag']} {x['type']} ({x['c']})" for x in b if sig and x['c'] and x['c'] > sig][:12], conc=''))
sky.sort(key=lambda t: (t['week'] or '9999', t['code']))
skk = {(t['sub'], t['disc']) for t in sky}

# ---------------- FTP (PMS FTP overview + Project MDR status) ----------------
MD, MDR_CUT = {}, None
if MDRF and MDRF.endswith('.json'):
    _m = json.load(open(MDRF, encoding='utf8')); MD = {k: tuple(v) for k, v in _m['md'].items()}; MDR_CUT = _m['cut']
elif MDRF:
    import pandas as pd, os
    mx = pd.read_excel(MDRF, sheet_name='Project MDR', engine='pyxlsb', header=None, skiprows=8)
    mh = pd.read_excel(MDRF, sheet_name='Project MDR', engine='pyxlsb', header=None, nrows=9)
    assert mh.iloc[6, 33] == 'PQC Returned Code' and mh.iloc[6, 88] == 'IVS Review Status' and mh.iloc[6, 89] == 'IVS Returned Code', 'MDR column layout changed'
    mt = mx[(mx[1].astype(str).str.strip() == '1.10 Testing & Commissioning') & (mx[0].astype(str).str.strip() == 'Latest')]
    nz_ = lambda v: '' if pd.isna(v) else str(v).strip()
    for _, r in mt.iterrows():
        no = str(r[2]).strip()
        if '-PCD-' not in no: continue
        rev, pst, pc_, ist, ic = nz_(r[6]), nz_(r[32]), nz_(r[33]), nz_(r[88]), nz_(r[89])
        rc = (rev + ' · ' if rev else '') + ('Under PQC review' + (' (overdue)' if pst == 'Overdue' else '') if pc_ == 'UR' or pst in ('Reviewing', 'Overdue') and not pc_ else pc_ or 'Not returned')
        iv = 'Not sent to IVS' if not ist and not ic else ('Under review' + (' (overdue)' if ist == 'Overdue' else '')) if ic == 'UR' or ist in ('Reviewing', 'Overdue') else 'No comment' if ic.lower().startswith('no comment') else ic or ist
        MD[no] = (rc, iv)
    m = re.search(r'Cut off (\d{4}-\d{2}-\d{2})', os.path.basename(MDRF)); MDR_CUT = m.group(1) if m else None
if MDROUT: json.dump(dict(cut=MDR_CUT, md={k: v for k, v in MD.items() if '-CLQ' in k}), open(MDROUT, 'w', encoding='utf8'), ensure_ascii=False)
FR = grp([dict(sub=r[0], tag=r[1], td=r[2] or '', disc=r[3] or '', p=(r[4] or 0) / 100, c=d10(r[5]), ps=d10(r[6]), pf=d10(r[7])) for r in pms['ftp']], lambda x: x['tag'])
def lin(a, b, d):
    if not a or not b: return 0.0
    a, b = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    return 1.0 if d >= b else 0.0 if d < a else min(1.0, ((d - a).days + 1) / max(1, (b - a).days + 1))
S_COMM = sched.get('comm', {})
FTPCOMM = sched.get('ftp_comm', {})   # FTP no -> commissioning activity ids of the schedule (kept in sched.json)
cnt = lambda L: ' · '.join(f'{k} {v}' for k, v in sorted(collections.Counter(x['cat'] for x in L).items())) or '-'
ftp, ftp_detail, ftp_punch = [], [], []
for tag, rows in sorted(FR.items()):
    no = tag.split('-')[-2]; desc = re.sub(r'^LQ PLATFORM\s*-\s*(FTP FOR\s*)?', '', rows[0]['td']).strip()
    cl = [S_COMM[i] for i in FTPCOMM.get(no, []) if i in S_COMM]
    n2s = min((c['start'] for c in cl), default=''); n2c = max((c['finish'] for c in cl), default='')
    rs, rf = rev('ftp', no); fs, ff = rs or n2s, rf or n2c; fs = min(fs, ff) if fs and ff else fs or ff   # dates the KPIs use
    p = max(x['p'] for x in rows); n2p = lin(fs, ff, DD)
    wk = max(0.0, lin(fs, ff, WE) - lin(fs, ff, WS - dt.timedelta(days=1))); nxt = max(0.0, lin(fs, ff, NE) - lin(fs, ff, NS - dt.timedelta(days=1)))
    state = 'Completed' if p >= 1 else 'Delay' if p < n2p - 1e-9 else 'Not yet started' if p <= 0 else 'Ongoing'
    keys = sorted({(x['sub'], x['disc']) for x in rows})
    ia = [x for k in keys for x in IA.get(k, [])]; ib = [x for k in keys for x in IB.get(k, [])]; pk = [x for k in keys for x in PK.get(k, [])]
    subs = sorted({k[0] for k in keys})
    status = f"{len(subs)} subsystem(s): " + ', '.join(s_[5:] for s_ in subs) + f"\nITR-A {sum(1 for x in ia if not x['c'])} open of {len(ia)} | ITR-B {sum(1 for x in ib if not x['c'])} open of {len(ib)} | Punch A {sum(1 for x in pk if x['cat'] == 'A')} / B {sum(1 for x in pk if x['cat'] == 'B')} open"
    rc, iv = MD.get(tag, ('', ''))
    ftp.append(dict(no=no, code=tag, desc=desc, n2s=n2s, n2c=n2c, rvs=rs, rvc=rf, var=state, steps=1, p0=p, p=p, wk=round(wk, 4), act=0.0, nxt=round(nxt, 4), pic='', status=status, cons='',
                    rcode=rc, ivs=iv, label=f"{no} {desc[:30]}", n2p=round(n2p, 4), tfin=ff, state=state, pqc='Code 1' if 'Code 1' in rc else 'Not Code 1',
                    ivsq='Comments' if iv == 'Comments' else 'No comment' if iv in ('No comment', 'Approved') else 'Under review' if iv.startswith('Under review') else 'Not sent'))
    for k in keys:
        a_, b_, l_ = IA.get(k, []), IB.get(k, []), PK.get(k, []); c_ = CCD.get(k)
        ftp_detail.append(dict(ftp=no, sub=k[0], disc=k[1], ccs={'Completed': 'Full CC-DAC', 'Partial': 'Partial CC-DAC', 'Not Completed': 'CC-DAC not signed'}.get(ccstat(k), 'No CC-DAC'),
                               ccact=c_['a'] if c_ else '', ccplan=c_['e'] if c_ else '', itra=f"{sum(1 for x in a_ if not x['c'])} open / {len(a_)}" if a_ else '-',
                               itrb=f"{sum(1 for x in b_ if not x['c'])} open / {len(b_)}" if b_ else '-', pa=sum(1 for x in l_ if x['cat'] == 'A'),
                               pl_mdr=cnt([x for x in l_ if x['pcat'] == 'MDR punch']), pl_con=cnt([x for x in l_ if x['pcat'] == 'Construction punch']),
                               pl_pre=cnt([x for x in l_ if x['pcat'] == 'Precom punch']), pl_oth=cnt([x for x in l_ if x['pcat'] == 'Other punch']), remark=''))
        ftp_punch += [dict(pun(x), ftp=no) for x in l_]
ftp.sort(key=lambda f: f['no'])
K['ftp_p'] = sum(f['p'] for f in ftp) / len(ftp) if ftp else 0; K['ftp_delay'] = sum(1 for f in ftp if f['state'] == 'Delay')

# ---------------- rundown (% still to do per week-ending Sunday) ----------------
dates = [x['p'] for x in B + A if x['p']] + [c['pl'] for c in ccs if c['pl']]
d0 = min(dates); d1 = max(max(dates), iso(DD))
w = dt.date.fromisoformat(d0); w = w + dt.timedelta(days=6 - w.weekday()); W = []
while iso(w) <= d1 or len(W) < 2:
    W.append(w); w += dt.timedelta(days=7)
    if iso(w) > d1 and iso(W[-1]) >= d1: break
cum = lambda vals: [sum(1 for v in vals if v and v <= iso(x)) for x in W]
rundown = dict(weeks=[iso(x) for x in W], data_date=iso(DD), tot=dict(b=len(B), a=len(A), a_plan=len(A), cc=len(ccs)),
               cum=dict(b_plan=cum([x['p'] for x in B]), b_act=cum([x['c'] for x in B]), a_plan=cum([x['p'] for x in A]), a_act=cum([x['c'] for x in A]),
                        cc_plan=cum([c['pl'] for c in ccs]), cc_act=cum([c['a'] for c in ccs])), ftp_w={})
if ftp:
    rundown['tot'].update(f=1000, f_n=len(ftp))
    rundown['cum']['f_plan'] = [round(sum(lin(f['n2s'], f['n2c'], x) for f in ftp) / len(ftp) * 1000, 2) for x in W]
    # actual: last PMS snapshot on or before each Sunday; before the first snapshot = nothing done yet (100 % still to do, same rule as CPP, user 21-Dec-26)
    FH = sorted((json.load(open(FHF, encoding='utf8')).get('LQP') or {}).items()) if FHF else []
    def fact(x):
        s_ = [p for d, p in FH if d <= iso(x)]
        return round(sum(min(1, s_[-1].get(f['no'], 0)) for f in ftp) / len(ftp) * 1000, 2) if s_ else 0.0
    rundown['cum']['f_act'] = [round(K['ftp_p'] * 1000, 2) if x == WE else None if x > WE else fact(x) for x in W]

# ---------------- highlights ----------------
hl = []
for sec in iss:
    rows = sec['rows']
    if rows == 'milestones':
        rows = [[m['id'], m['name'] + ' – planned ' + dt.date.fromisoformat(m['date']).strftime('%d-%b-%y') + (' (date passed)' if m['date'] < iso(DD) else ''), ''] for m in sched['milestones']]
    for i, (where, issue, action) in enumerate(rows):
        hl.append(dict(section=sec['section'], issue=issue, where=where, action=action, disc='', origin='lqp', key=sec['section'] + '|' + where, orig={}, id=f"lqp{len(hl)}"))

meta = dict(cutoff=iso(DD), week=f"Week {DD.isocalendar()[1]}  ({WS.strftime('%d-%b')} to {WE.strftime('%d-%b-%y')})", ws=iso(WS), we=iso(WE),
            generated=dt.datetime.now().strftime('%d-%b-%Y %H:%M'), source=f"LQP: PMS {AT.strftime('%d-%b-%y %H:%M')} (LQ TOPSIDE: LQ MODULE + LQ UTILITY) + LQP schedule {SCH_DATE}" + (f" + revised plan {dt.date.fromisoformat(REV['at']).strftime('%d-%b-%y')}" if REV else ''),
            cutoff_label=AT.strftime('%d-%b-%Y %H:%M') + ' (PMS data)', week_range=f"{WS.strftime('%d-%b')} to {WE.strftime('%d-%b-%Y')}", module='LQP', mdr_cut=MDR_CUT)
data = dict(meta=meta, kpi=K, hist=hist, by_disc=by_disc, precom=precom, itrb_kpi=itrb_kpi, cc=cc, skyline=sky, rundown=rundown, highlights=hl, hl_cols=[], hl_hidden=[],
            pc_itra=[it_row(x) for x in A if (x['sub'], x['disc']) in pck and not x['c']],
            pc_punch=[pun(x) for x in PL if (x['sub'], x['disc']) in pck and x['pcat'] in ('MDR punch', 'Construction punch')],
            pc_itrb=[dict(it_row(x), plan=x['e']) for x in B if (x['sub'], x['disc']) in (pck | skk) and not x['c']],
            pc_pab=sorted([pun(x) for x in PL if (x['sub'], x['disc']) in (pck | skk) and x['cat'] in ('A', 'B')], key=lambda r: (r['sub'], r['disc'], r['cat'])),
            cc_itra=[it_row(x) for x in A if (x['sub'], x['disc']) in cck and not x['c']],
            cc_punch=[dict(sub=x['sub'], disc=x['disc'], no=x['no'], tag=x['tag'], desc=x['desc'], by=x['by'], due=x['due']) for x in PL if (x['sub'], x['disc']) in cck and x['cat'] == 'A'],
            ftp=ftp, lt=[], vm=[], walkdowns=[], itrb_week=[], cc_disc=[], punch_disc={}, precom_pie=precom_pie, ftp_detail=ftp_detail, ftp_punch=ftp_punch,
            cls_it=[[x['sub'], x['disc'], x['tag'], x['type'], x['td'], x['sc'], x['c']] for x in IT if x['c']], cls_pl=pms.get('plc') or [],
            dac=dict(cc={'|'.join(k): c['a'] for k, c in CCD.items() if c['a']}, pc={'|'.join(k): c['a'] for k, c in PCD.items() if c['a']}))   # closed items for the pop-ups (user 02-Jan-27)

# ---------------- LQP layout (patch on the CPP config in the page) ----------------
UD = 'Under development for LQP'
cfg = dict(
    title='BB1 LQP (LQ Module + LQ Utility) – MC / Pre-commissioning',
    # each tile = a CPP tile (base) with overrides, or an 'undev' placeholder
    tiles=[dict(base='status'), dict(base='itrb_disc', Options='chips=subc; chips_labels=subc:Subcontractor'),
           dict(base='precom_pies', optdel='chips_default'), dict(base='rundown', Title='BB1 – LQP Rundown Chart'),
           dict(base='ftp_prog'), dict(base='precom_sum')],
    cards=[dict(Row=1, Order=1, Label='CC-DAC', Value='{cc_a} / {cc_t}', Sub='signed / target this week', Show='Y'),
           dict(Row=1, Order=2, Label='ITR-B (all)', Value='{itrb_a} / {itrb_t}', Sub='done / weekly plan · {itrb_pk_done:num} of {itrb_pk:num} subsystem-disc. done', Show='Y'),
           dict(Row=2, Order=1, Label='ITR-B done', Value='{itrb_pct:pct}', Sub='{itrb_rem:num} open of {itrb_tot:num}', Show='Y'),
           dict(Row=2, Order=2, Label='ITR-A done', Value='{itra_pct:pct}', Sub='{itra_rem:num} open of {itra_tot:num}', Show='Y'),
           dict(Row=2, Order=3, Label='CC-DAC signed', Value='{cc_signed:num} / {cc_keys:num}', Sub='Full <b>{cc_full:num}</b> · Partial <b>{cc_partial:num}</b>', Show='Y'),
           dict(Row=2, Order=4, Label='PC-DAC signed', Value='{pc_a:num} / {pc_t:num}', Sub='Full <b>{pc_full:num}</b> · Partial <b>{pc_partial:num}</b>', Show='Y'),
           dict(Row=2, Order=5, Label='CSSC signed', Value='{cssc_a:num} / {cssc_t:num}', Sub='{cssc_pct:pct} signed', Show='Y'),
           dict(Row=2, Order=6, Label='RFC signed', Value='{rfc_a:num} / {rfc_t:num}', Sub='{rfc_pct:pct} signed', Show='Y')],
    pages={'precom': dict(Note='LQP: Active = packages (subsystem + discipline) with ITR-B planned this week (or overdue), next week, completed this week, a delay, or a signed PC-DAC. Plan start / Plan finish = the "Pre-commissioning ..." line of the subsystem in the LQP schedule; the revised dates come from the LQP KPI Google Sheet and replace the plan dates where given; weekly plan = ITR-B not done before the week spread from start to finish (same rule as CPP). Click CC-DAC / PC-DAC for details.'),
           'sky': dict(Note='LQP: one tile per subsystem + discipline with ITR-B, in the week (ending Sunday) of its Revised finish, or its Plan finish ("Pre-commissioning ..." line of the LQP schedule) where no revised date is given. Colour = PC-DAC status. Click a tile for details.'),
           'cc': dict(Note='LQP: Active = CC-DACs not signed and due up to next Sunday, plus those signed this week; All packages = every CC-DAC not signed. Target date = the "Walk-down for ... - CSSC Acceptance" date of the subsystem in the LQP schedule (same for every discipline of the subsystem). The Revised finish (LQP KPI Google Sheet) replaces it where given; the Band follows it.'),
           'ftp': dict(Note='LQP: FTPs from the PMS FTP overview (LQ TOPSIDE). Plan start / Plan finish = the "Commissioning for <system>" line(s) of the LQP schedule; the revised dates (LQP KPI Google Sheet) replace them where given; progress = PMS; returned code / IVS status = Project Master Document Register. Click a Description for the subsystems, CC-DAC / ITR / punch status and the open punch list. Read-only for now.'),
           'lt': dict(hide=1), 'vm': dict(hide=1),   # no LQP leak test source, Vendor Mob not needed (user 30-Dec-26)
           'hl': dict(Note='LQP: issues from the LQ commissioning daily report (18-Dec-26). Read-only for now.', readonly=1)},
    headers={'ftp.n2s': 'Plan start', 'ftp.n2c': 'Plan finish', 'precom.n2s': 'Plan start', 'precom.n2c': 'Plan finish', 'cc.wd': 'Target date', 'ftp.rvc': 'Revised finish'},
    allrows=1, add=[dict(after='cc.wd', Header='Revised start', Field='rvs'), dict(after='cc.rvs', Header='Revised finish', Field='rvc')],
    drop=['cc.n02', 'cc.plan'])
json.dump(dict(data=data, cfg=cfg), open(OUT, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
print('LQP: data', iso(DD), '| ITR-B', K['itrb_tot'], 'open', K['itrb_rem'], '| this week ITR-B', K['itrb_a'], '/', K['itrb_t'], '| CC-DAC', K['cc_signed'], '/', K['cc_keys'],
      '| precom rows', len(precom), '| CC-DAC plan rows', len(cc), '| skyline', len(sky), dict(collections.Counter(t['st'] for t in sky)), '| rundown weeks', len(W), '| highlights', len(hl))
