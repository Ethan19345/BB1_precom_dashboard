"""Leak test status for the CPP Leak Test page from the Google Sheet "N2/He Leak Test Monitor".

usage: python tools/leaktest.py <sheet exported as .xlsx (keeps text colours; a CSV does not)> <yyyymmdd of the export> <leaktest.json>
  LT Status              progress (COMPLETED %), TEST DATE -> actual start = earliest, last = latest date, test pack status, ITR-B status
  CONSTRUCTION HANDOVER  hydrotest / reinstatement / piping punch / vendor package / DAC notes; instrument valves: only a BLUE note that is
                         not Done is an open issue (user 25-Dec-26; VENT = venting point, black / red text = no issue)
  LT Readiness           P05-A completed / hydrotest quantity
Seal the output to base/leaktest.sealed (never commit it readable). Never prints sheet contents.
"""
import datetime as dt, json, re, sys
import openpyxl
from openpyxl.cell.rich_text import CellRichText, TextBlock

src, day, out = sys.argv[1:4]
D = dt.datetime.strptime(day, '%Y%m%d').date()
wb = openpyxl.load_workbook(src, rich_text=True, data_only=True)
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
s = lambda v: '' if v is None else str(v).strip()
isdt = lambda v: isinstance(v, (dt.datetime, dt.date))


def dates(v):
    """dates in a TEST DATE cell; '28-NOV' has no year: the year closest to the export date"""
    if isdt(v): return [v.date() if isinstance(v, dt.datetime) else v]
    t, res = s(v), []
    for m in re.finditer(r'\b(\d{1,2})/(\d{1,2})/(20\d\d)\b', t): res.append(dt.date(int(m[3]), int(m[1]), int(m[2])))   # sheet locale m/d/yyyy
    for m in re.finditer(r'\b(\d{1,2})[-\s]([A-Za-z]{3})[a-z]*(?:[-\s](\d{2,4}))?\b', t):
        mo = MON.get(m[2].upper())
        if not mo: continue
        try:
            if m[3]: y = int(m[3]); res.append(dt.date(y + 2000 if y < 100 else y, mo, int(m[1])))
            else: res.append(min((dt.date(y, mo, int(m[1])) for y in (D.year - 1, D.year, D.year + 1)), key=lambda x: abs((x - D).days)))
        except ValueError: pass
    return res


def subs(v):
    if isdt(v): return [f'{v.day:02d}-{v.month:02d}']   # '30-01' typed in the sheet became a date
    return re.findall(r'\b\d\d-\d\d\b', s(v))


def tpkey(v):
    m = re.match(r'CPPT-ON-LT-TP-(\d+)([A-Z]?)\b\s*-?\s*(PART\s*\d+)?', s(v).upper())
    return (f'TP-{int(m[1]):02d}{m[2]}', re.sub(r'\s+', ' ', re.sub(r'PART\s*', 'Part ', m[3])) if m[3] else '') if m else (None, '')


def cols(ws, row, names):
    h = {re.sub(r'\s+', ' ', s(c.value)).upper(): c.column for c in ws[row] if c.value}
    res = {}
    for k, n in names.items():
        res[k] = next((c for t, c in h.items() if t.startswith(n)), None)
        assert res[k], f'column "{n}" not found in {ws.title}'
    return res


def blue(font):
    c = font.color if font is not None else None
    if c is None or c.type != 'rgb' or not isinstance(c.rgb, str): return False
    r, g, b = (int(c.rgb[-6:][i:i + 2], 16) for i in (0, 2, 4))
    return b >= 150 and r < 110 and g < 140 and b - max(r, g) > 60


def bluelines(cell):
    """[(line, blue part of the line)]"""
    v, base = cell.value, blue(cell.font)
    seg = [(x.text, blue(x.font)) if isinstance(x, TextBlock) else (x, base) for x in v] if isinstance(v, CellRichText) else [(s(v), base)]
    lines = [['', '']]
    for t, b in seg:
        for i, p in enumerate(t.split('\n')):
            if i: lines.append(['', ''])
            lines[-1][0] += p; lines[-1][1] += p if b else ''
    return [(a.strip(), b.strip()) for a, b in lines if a.strip()]


VN = [(r'chưa lắp( valve)?', 'not installed'), (r'ins nghiệm thu', 'INS accepted'), (r'hoàn thiện itr', 'ITR completed'), (r'\bongoing check\b', 'check ongoing')]


def note(t):
    t = t.strip(' ():;-')
    for a, b in VN: t = re.sub(a, b, t, flags=re.I)
    return t


def txt(v):
    if isdt(v): return f'{v.day:02d}-{v:%b-%y}'
    t = re.sub(r'([:,])\s*;\s*', r'\1 ', '; '.join(x.strip() for x in s(v).split('\n') if x.strip()))
    return '' if t.upper() in ('UPDATE', 'N/A') else 'Done' if t.upper().strip(';. ') == 'DONE' else t


ws = wb['LT Status']
c = cols(ws, 1, dict(tp='TP NUMBER', sub='SUB-SYSTEM', date='TEST DATE', pct='COMPLETED', qty="ITR-B Q'TY", pack='TEST PACK STATUS', itr='ITR-B STATUS'))
rows = []
for r in range(2, ws.max_row + 1):
    g = lambda k: ws.cell(r, c[k]).value
    k, _ = tpkey(g('tp'))
    if not k: continue
    p = g('pct'); p = p if isinstance(p, (int, float)) else float(s(p).rstrip('%') or 0) / (100 if '%' in s(p) else 1)
    d = sorted(dates(g('date')))
    rows.append(dict(tp=k, subs=subs(g('sub')), p=round(min(1, p / 100 if p > 1 else p), 4), a=d[0].isoformat() if d else '', z=d[-1].isoformat() if d else '',
                     qty=g('qty') if isinstance(g('qty'), (int, float)) else None, pack=txt(g('pack')), itr=txt(g('itr'))))
ws = wb['CONSTRUCTION HANDOVER']
c = cols(ws, 2, dict(tp='LEAK TEST PACK', plan='LEAK TEST PLAN', ht='HYDROTEST', rein='REINSTATEMENT', pun='PUNCH LIST PIPING', val='LIST OF INSTRUSMENT VALVE',
                     ven='VENDOR PACKAGE', pdac='PIPING DAC', mdac='MEC DAC', rem='REMARK'))
hand = []
for r in range(3, ws.max_row + 1):
    k, part = tpkey(ws.cell(r, c['tp']).value)
    if not k: continue
    h = dict(tp=k, part=part, **{x: txt(ws.cell(r, c[x]).value) for x in ('plan', 'ht', 'rein', 'pun', 'ven', 'pdac', 'mdac', 'rem')})
    h['val'] = []
    for line, b in bluelines(ws.cell(r, c['val'])):
        if not b or re.search(r'done', b, re.I): continue
        tag = re.match(r'[A-Z]{2,5}\s*-\s*\d{3,4}[A-Z]?(?:-\d+)?[A-Z]?', line)
        n = note(b[len(tag[0]):] if tag and b.startswith(tag[0]) else b)
        h['val'].append([tag[0] if tag else line, n or 'open', 1 if re.search(r'\bVENT\b', line) else 0])
    hand.append(h)
ready = {}
if 'LT Readiness' in wb.sheetnames:
    for r in wb['LT Readiness'].iter_rows(min_row=2, max_col=3, values_only=True):
        k, _ = tpkey(r[0])
        if k and isinstance(r[1], (int, float)): ready[k] = [int(r[2] or 0), int(r[1])]
json.dump(dict(date=D.isoformat(), rows=rows, hand=hand, ready=ready), open(out, 'w', encoding='utf8'), ensure_ascii=False)
print('leak test:', len(rows), 'test packs,', sum(x['p'] >= 1 for x in rows), 'at 100%,', sum(0 < x['p'] < 1 for x in rows), 'partial,', len(hand),
      'handover rows,', sum(len(h['val']) for h in hand), 'open valve notes')
