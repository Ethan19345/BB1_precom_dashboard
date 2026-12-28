"""FTP progress history for the rundown chart: PMS only gives today's progress, so one snapshot per day is kept.
usage: python tools/ftphist.py <out.json> <history .json | PMS live .json> [...]   (history first; CPP and LQP PMS files mixed)
Output {"CPP": {"yyyy-mm-dd": {"500xx": 0..1}}, "LQP": {...}}. Seal it to base/ftphist.sealed (never commit it readable). Prints counts only."""
import json, sys, datetime as dt
out, files, H = sys.argv[1], sys.argv[2:], {'CPP': {}, 'LQP': {}}
seen = {}
for f in files:
    j = json.load(open(f, encoding='utf8'))
    if j.get('source') != 'BB1 PMS live':
        assert set(j) <= {'CPP', 'LQP'}, 'not a history file'
        for m in j: H[m].update(j[m])
        continue
    m = j.get('module') or 'CPP'; at = j['at']
    d = (dt.datetime.fromisoformat(at.replace('Z', '+00:00')) + dt.timedelta(hours=7)).date().isoformat()
    p = {}
    for r in j.get('ftp') or []:
        no = str(r[1] or '').split('-')[-2:-1]
        if no: p[no[0]] = max(p.get(no[0], 0), round(min(1, float(r[4] or 0) / (100 if float(r[4] or 0) > 1.0001 else 1)), 4))
    if p and at >= seen.get((m, d), ''): H[m][d] = p; seen[(m, d)] = at
json.dump(H, open(out, 'w', encoding='utf8'), separators=(',', ':'))
print('FTP history:', {m: f'{len(v)} days, newest {max(v, default="-")}' for m, v in H.items()})
