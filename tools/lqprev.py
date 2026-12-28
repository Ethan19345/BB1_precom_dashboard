"""LQP revised plan (user 28-Dec-26): Google Sheet "BB1 LQP - KPI following weeks (CC-DAC, PC-DAC, FTP)" (.xlsx export) -> rev.json for lqp.py --rev.
Sheets CC-DAC / PC-DAC (key Subsystem + Discipline) and FTP (key FTP no.), columns Revised start / Revised finish found by header; blank = keep the schedule date.
Prints counts only, plus the keys it leaves out (text instead of a date, start after finish, finish more than LIMIT away = probably a typing error).
usage: python lqprev.py <sheet .xlsx> <yyyy-mm-dd of the export> <rev.json>"""
import sys, json, datetime as dt, openpyxl
src, day, out = sys.argv[1:4]
LIMIT = (dt.date.fromisoformat(day) + dt.timedelta(days=270)).isoformat()
wb = openpyxl.load_workbook(src, data_only=True); R = dict(at=day, cc={}, pc={}, ftp={})
for name, key, cols in (('CC-DAC', 'cc', ('Subsystem', 'Discipline')), ('PC-DAC', 'pc', ('Subsystem', 'Discipline')), ('FTP', 'ftp', ('FTP no.',))):
    rows = list(wb[name].iter_rows(values_only=True)); h = next(i for i, r in enumerate(rows) if 'Revised finish' in r); H = [str(c or '').strip() for c in rows[h]]
    ix = [H.index(c) for c in cols]; a, b = H.index('Revised start'), H.index('Revised finish'); blank, bad = 0, []
    for r in rows[h + 1:]:
        k = '|'.join(str(int(r[i]) if isinstance(r[i], float) else r[i] or '').strip() for i in ix)
        if not k.strip('|'): continue
        v = [x.date().isoformat() if isinstance(x, dt.datetime) else x.isoformat() if isinstance(x, dt.date) else x for x in (r[a], r[b])]
        if v[0] in (None, '') and v[1] in (None, ''): blank += 1; continue
        if any(x not in (None, '') and not (isinstance(x, str) and len(x) == 10 and x[4] == '-' and '2026-01-01' <= x <= LIMIT) for x in v) or (v[0] and v[1] and v[0] > v[1]): bad.append(k); continue
        R[key][k] = [v[0] or '', v[1] or '']
    print(name, 'revised', len(R[key]), '| blank', blank, '| left out', bad)
json.dump(R, open(out, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
