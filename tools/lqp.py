"""BB1 LQP module data for the weekly dashboard (user 20-Dec-26).

Builds the LQP datasets from
  * the LQP PMS bookmark file (BB1 LQP PMS live <ts>.json = LQ MODULE + LQ UTILITY, temporary 00 systems excluded)
  * the LQP Precom / Commissioning schedule (sched.json, read from the L01 18-Nov-26 PDF by lqpsched.py)
  * LQP highlights (issues.json: schedule milestones + issues from the LQ commissioning daily report)
Output: JSON {data, cfg} that dash.py embeds as LQPDATA. Pages / tiles not yet built for LQP show "Under development".

Rules (LQP, no weekly report yet):
  - ITR-B plan date = schedule pre-commissioning finish of the subsystem (PMS PlanFinish when the subsystem is not in the schedule)
  - ITR-A plan date = PMS PlanFinish; CC-DAC plan = PMS CC-DAC certificate PlanFinishDate (schedule construction completion when blank)
  - all subcontractors (VSP / POS) count; week = Mon-Sun containing the PMS data date
usage: python lqp.py <BB1 LQP PMS live .json> <sched.json> <issues.json> <out.json>
"""
import sys, json, re, collections, datetime as dt

pms, sched, iss = (json.load(open(p, encoding='utf8')) for p in sys.argv[1:4])
OUT = sys.argv[4]
S = sched['subs']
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
for x in IT:
    if x['type'].endswith('-B'): x['p'] = (S.get(x['sub'], {}).get('pc_f') or x['p'])
PL = [dict(sub=r[0], no=r[1], tag=r[2], cat=str(r[3] or '').upper(), desc=r[4] or '', by=r[5] or '', disc=r[6] or '', phase=r[7] or '', due=d10(r[8])) for r in pms['pl']]
for x in PL: x['pcat'] = pcat(x['phase'])
PLS = collections.defaultdict(lambda: [0, 0])
for k, v in pms.get('pls', {}).items():
    PLS[tuple(k.split('|'))] = v
CT = [dict(sub=r[0], disc=r[1] or '', name=r[2], a=d10(r[3]), pl=d10(r[4])) for r in pms['ct']]
for c in CT:
    m = re.match(r'^([A-Z]+)-(CC|PC)-DAC$', c['name'])
    if m and not c['disc']: c['disc'] = CERTD.get(m.group(1), '')
    if m and m.group(2) == 'CC' and not c['pl']: c['pl'] = S.get(c['sub'], {}).get('cc_f', '')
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
K['cc_t'] = sum(1 for c in ccs if inw(c['pl'], WS, WE)); K['cc_a'] = sum(1 for c in ccs if inw(c['a'], WS, WE))
K['cc_next'] = sum(1 for c in ccs if not c['a'] and inw(c['pl'], NS, NE))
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

precom, itrb_kpi = [], []
for k, b in sorted(IB.items()):
    sub, disc = k; pc = PCD.get(k)
    tot = len(b); rem = sum(1 for x in b if not x['c'])
    wk = sum(1 for x in b if inw(x['p'], WS, WE) or (x['p'] and x['p'] < iso(WS) and not x['c']))
    act = sum(1 for x in b if inw(x['c'], WS, WE)); nxt = sum(1 for x in b if not x['c'] and inw(x['p'], NS, NE))
    plan = S.get(sub, {}).get('pc_f', '') or max((x['p'] for x in b), default='')
    var = 'Completed' if rem == 0 else 'Delay' if plan and plan < iso(DD) else 'On track'
    pa = sum(1 for x in PK.get(k, []) if x['cat'] == 'A'); pb = sum(1 for x in PK.get(k, []) if x['cat'] == 'B')
    last = max((x['c'] for x in b if x['c']), default='')
    if pc and pc['a']: st = 'Full' if rem == 0 and last <= pc['a'] and pa + pb == 0 else 'Partial'
    elif rem == 0 and pa + pb == 0: st = 'Ready'
    else: st = 'Not signed'
    why = ([f'{rem} ITR-B open'] if rem else (['last ITR-B completed after the PC-DAC date'] if pc and pc['a'] and last > pc['a'] else [])) + ([f'{pa} punch A open'] if pa else []) + ([f'{pb} punch B open'] if pb else [])
    subc = ' / '.join(s for s, _ in collections.Counter(x['sc'] for x in b if x['sc']).most_common())
    listed = 'PC-DAC signed' if pc and pc['a'] else ('Active (plan / next week / delay)' if wk or nxt or act or var == 'Delay' else '')
    if listed:
        precom.append(dict(sub=sub, desc=SD.get(sub, ''), disc=disc, cc=ccstat(k), var=var, n2c=plan, rvc='', tot=tot, rem=rem, wk=wk, act=act, nxt=nxt, conc='', pic='', subc=subc,
                           short=max(0, wk - act), listed=listed, pcdac=st, pcdac_date=pc['a'] if pc else '',
                           pcdac_note=(f"PC-DAC signed {pc['a']}" if pc and pc['a'] else 'PC-DAC not signed') + (' – ' + ', '.join(why) if why else '')))
    if wk or act or nxt:
        itrb_kpi.append(dict(sub=sub, disc=disc, subc=subc.split(' / ')[0] if subc else '', wk=wk, act=act, short=max(0, wk - act), nxt=nxt, ccs=ccstat(k)))
precom.sort(key=lambda r: (r['listed'] != 'Active (plan / next week / delay)', r['n2c'] or '9999', r['sub'], r['disc']))
by_disc = []
for d in sorted({x['disc'] for x in B}):
    x = [y for y in B if y['disc'] == d]; ks = {(y['sub'], y['disc']) for y in x}
    by_disc.append(dict(disc=d, packages=len(ks), tot=len(x), rem=sum(1 for y in x if not y['c']), pct=sum(1 for y in x if y['c']) / len(x),
                        wk=sum(r['wk'] for r in precom if r['disc'] == d), act=sum(1 for y in x if inw(y['c'], WS, WE)), nxt=sum(1 for y in x if not y['c'] and inw(y['p'], NS, NE))))

# ---------------- CC-DAC Plan rows: not signed and planned up to next Sunday, or signed this week ----------------
cc = []
for k, c in sorted(CCD.items()):
    sub, disc = k
    plan = c['pl'] or S.get(sub, {}).get('cc_f', '')
    if c['a'] and not inw(c['a'], WS, WE): continue
    if not c['a'] and not (plan and plan <= iso(NE)): continue
    oa = [x for x in IA.get(k, []) if not x['c']]; pa = [x for x in PK.get(k, []) if x['cat'] == 'A']
    band = 'Signed this week' if c['a'] else 'Backlog' if plan < iso(WS) else 'This week' if plan <= iso(WE) else 'Next week'
    ty = collections.Counter(x['type'] for x in oa)
    fd = lambda x: dt.date.fromisoformat(x).strftime('%d-%b-%y')
    remark = ('Signed ' + fd(c['a']) + '. ' if c['a'] else '') + (('Remaining ' + ', '.join(f'{n} {t}' for t, n in sorted(ty.items())) + '. ') if oa else '') + (f'{len(pa)} Punch A to close.' if pa else '') + ('' if oa or pa or c['a'] else 'Ready for WD')
    cc.append(dict(sub=sub, desc=SD.get(sub, ''), disc=disc, itra=len(oa), pla=len(pa), n02=S.get(sub, {}).get('cc_f', ''), wd=S.get(sub, {}).get('wd', ''), plan=plan,
                   band=band, listed='Plan (backlog / this / next week)' if not c['a'] else 'Signed this week', act=c['a'], remark=remark.strip(), pqc='', pic='',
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
    dd = S.get(sub, {}).get('pc_f') or (pc['pl'] if pc else '') or ''
    src = 'LQP schedule (pre-commissioning finish)' if S.get(sub, {}).get('pc_f') else ('PC-DAC plan in PMS' if dd else 'No date')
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

# ---------------- highlights ----------------
hl = []
for sec in iss:
    rows = sec['rows']
    if rows == 'milestones':
        rows = [[m['id'], m['name'] + ' – planned ' + dt.date.fromisoformat(m['date']).strftime('%d-%b-%y') + (' (date passed)' if m['date'] < iso(DD) else ''), ''] for m in sched['milestones']]
    for i, (where, issue, action) in enumerate(rows):
        hl.append(dict(section=sec['section'], issue=issue, where=where, action=action, disc='', origin='lqp', key=sec['section'] + '|' + where, orig={}, id=f"lqp{len(hl)}"))

meta = dict(cutoff=iso(DD), week=f"Week {DD.isocalendar()[1]}  ({WS.strftime('%d-%b')} to {WE.strftime('%d-%b-%y')})", ws=iso(WS), we=iso(WE),
            generated=dt.datetime.now().strftime('%d-%b-%Y %H:%M'), source=f"LQP: PMS {AT.strftime('%d-%b-%y %H:%M')} (LQ MODULE + LQ UTILITY) + schedule {sched.get('rev', '')}",
            cutoff_label=AT.strftime('%d-%b-%Y %H:%M') + ' (PMS data)', week_range=f"{WS.strftime('%d-%b')} to {WE.strftime('%d-%b-%Y')}", module='LQP')
data = dict(meta=meta, kpi=K, hist=hist, by_disc=by_disc, precom=precom, itrb_kpi=itrb_kpi, cc=cc, skyline=sky, rundown=rundown, highlights=hl, hl_cols=[], hl_hidden=[],
            pc_itra=[it_row(x) for x in A if (x['sub'], x['disc']) in pck and not x['c']],
            pc_punch=[pun(x) for x in PL if (x['sub'], x['disc']) in pck and x['pcat'] in ('MDR punch', 'Construction punch')],
            pc_itrb=[dict(it_row(x), plan=x['p']) for x in B if (x['sub'], x['disc']) in (pck | skk) and not x['c']],
            pc_pab=sorted([pun(x) for x in PL if (x['sub'], x['disc']) in (pck | skk) and x['cat'] in ('A', 'B')], key=lambda r: (r['sub'], r['disc'], r['cat'])),
            cc_itra=[it_row(x) for x in A if (x['sub'], x['disc']) in cck and not x['c']],
            cc_punch=[dict(sub=x['sub'], disc=x['disc'], no=x['no'], tag=x['tag'], desc=x['desc'], by=x['by'], due=x['due']) for x in PL if (x['sub'], x['disc']) in cck and x['cat'] == 'A'],
            ftp=[], lt=[], vm=[], walkdowns=[], itrb_week=[], cc_disc=[], punch_disc={}, precom_pie=[], ftp_detail=[], ftp_punch=[])

# ---------------- LQP layout (patch on the CPP config in the page) ----------------
UD = 'Under development for LQP'
cfg = dict(
    title='BB1 LQP (LQ Module + LQ Utility) – MC / Pre-commissioning',
    # each tile = a CPP tile (base) with overrides, or an 'undev' placeholder
    tiles=[dict(base='status'), dict(base='itrb_disc', Options='chips=subc; chips_labels=subc:Subcontractor'),
           dict(Id='lqp_pies', Type='undev', Title='Precom Analysis', Width=7), dict(base='rundown', Title='BB1 – LQP Rundown Chart'),
           dict(Id='lqp_ftp', Type='undev', Title='FTP progress', Width=12), dict(base='precom_sum')],
    cards=[dict(Row=1, Order=1, Label='CC-DAC', Value='{cc_a} / {cc_t}', Sub='signed / planned this week', Show='Y'),
           dict(Row=1, Order=2, Label='ITR-B (all)', Value='{itrb_a} / {itrb_t}', Sub='done / planned this week', Show='Y'),
           dict(Row=1, Order=3, Label='ITR-A (all)', Value='{itra_a:num} / {itra_t:num}', Sub='done / planned this week', Show='Y'),
           dict(Row=1, Order=4, Label='Punch open', Value='A {punch_a:num}', Sub='B {punch_b:num}', Show='Y'),
           dict(Row=2, Order=1, Label='ITR-B done', Value='{itrb_pct:pct}', Sub='{itrb_rem:num} open of {itrb_tot:num}', Show='Y'),
           dict(Row=2, Order=2, Label='ITR-A done', Value='{itra_pct:pct}', Sub='{itra_rem:num} open of {itra_tot:num}', Show='Y'),
           dict(Row=2, Order=3, Label='CC-DAC signed', Value='{cc_signed:num} / {cc_keys:num}', Sub='Full <b>{cc_full:num}</b> · Partial <b>{cc_partial:num}</b>', Show='Y'),
           dict(Row=2, Order=4, Label='PC-DAC signed', Value='{pc_a:num} / {pc_t:num}', Sub='Full <b>{pc_full:num}</b> · Partial <b>{pc_partial:num}</b>', Show='Y'),
           dict(Row=2, Order=5, Label='CSSC / RFC', Value='{cssc_a:num} / {cssc_t:num}', Sub='RFC {rfc_a:num} / {rfc_t:num}', Show='Y')],
    pages={'precom': dict(Note='LQP: packages (subsystem + discipline) with ITR-B planned this week (or overdue), next week, completed this week, a delay, or a signed PC-DAC. Plan date = pre-commissioning finish in the LQP schedule (L01). Click CC-DAC / PC-DAC for details.'),
           'sky': dict(Note='LQP: one tile per subsystem + discipline with ITR-B, in the week (ending Sunday) of its pre-commissioning finish in the LQP schedule (else the PMS PC-DAC plan). Colour = PC-DAC status. Click a tile for details.'),
           'cc': dict(Note='LQP: CC-DAC certificates not signed with a plan date up to next Sunday (PMS plan date, else schedule construction completion), plus those signed this week. N02 column = schedule construction completion; Plan to WD = schedule CSSC walk-down.'),
           'ftp': dict(undev=1), 'lt': dict(undev=1), 'vm': dict(undev=1),
           'hl': dict(Note='LQP: key milestones from the LQP schedule (L01 18-Nov-26) and issues from the LQ commissioning daily report (18-Dec-26). Read-only for now.', readonly=1)},
    headers={'precom.n2c': 'Plan finish (L01)', 'precom.rvc': 'Completion (rev.)', 'cc.n02': 'CC finish (L01)', 'cc.wd': 'CSSC WD (L01)', 'cc.plan': 'CC-DAC plan (PMS)'})
json.dump(dict(data=data, cfg=cfg), open(OUT, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
print('LQP: data', iso(DD), '| ITR-B', K['itrb_tot'], 'open', K['itrb_rem'], '| this week ITR-B', K['itrb_a'], '/', K['itrb_t'], '| CC-DAC', K['cc_signed'], '/', K['cc_keys'],
      '| precom rows', len(precom), '| CC-DAC plan rows', len(cc), '| skyline', len(sky), dict(collections.Counter(t['st'] for t in sky)), '| rundown weeks', len(W), '| highlights', len(hl))
