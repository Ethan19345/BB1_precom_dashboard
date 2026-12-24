"""FTP document status (PQC returned code + IVS status) for CPP and LQ from the Project Master Document Register.

usage: python tools/mdrstat.py "<BlockB1-1.1.Project Master Document Register (Cut off yyyy-mm-dd) - Share.xlsb>" <mdr_status.json>
Rows: column A 'Latest', discipline '1.10 Testing & Commissioning', document no. with -PCD-. Needs pandas + pyxlsb.
Seal the output to base/mdr.sealed (never commit it readable); bb1crypt.py site puts it into the CPP and LQP FTP rows.
"""
import json, os, re, sys
import pandas as pd

src, out = sys.argv[1:3]
x = pd.read_excel(src, sheet_name='Project MDR', engine='pyxlsb', header=None)
assert x.iloc[6, 33] == 'PQC Returned Code' and x.iloc[6, 88] == 'IVS Review Status' and x.iloc[6, 89] == 'IVS Returned Code', 'MDR column layout changed'
cut = re.search(r'Cut off (\d{4}-\d{2}-\d{2})', os.path.basename(src)).group(1)
nz = lambda v: '' if pd.isna(v) else str(v).strip()
md = {}
for _, r in x.iloc[8:].iterrows():
    no = nz(r[2])
    if nz(r[0]) != 'Latest' or nz(r[1]) != '1.10 Testing & Commissioning' or '-PCD-' not in no: continue
    rev, ps, pc, ist, ic = (nz(r[i]) for i in (6, 32, 33, 88, 89))
    over = lambda s: ' (overdue)' if s == 'Overdue' else ''
    rc = (rev + ' · ' if rev else '') + ('Under PQC review' + over(ps) if pc == 'UR' or ps in ('Reviewing', 'Overdue') and not pc else pc or 'Not returned')
    iv = ('Not sent to IVS' if not ist and not ic else 'Under review' + over(ist) if ic == 'UR' or ist in ('Reviewing', 'Overdue')
          else 'No comment' if ic.lower().startswith('no comment') else ic or ist)
    md[no] = [rc, iv]
json.dump(dict(cut=cut, md=md), open(out, 'w', encoding='utf8'), ensure_ascii=False)
print('MDR cut-off', cut, '|', sum('-CPPT-' in k for k in md), 'CPP and', sum('-CLQ' in k for k in md), 'LQ documents')
