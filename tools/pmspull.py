"""Pull BB1 CPP Topsides live data from PMS (same data as the dashboard bookmark).

Usage:  python tools/pmspull.py <out.json>
Env:    PMS_USER, PMS_PASS  (GitHub secrets - never printed)
Output: the same 'BB1 PMS live' JSON the bookmark saves (source/version/at/counts/itr/pl/ct).
Only counts are printed, so the workflow log shows no project data.
"""
import datetime, json, os, re, sys, time
import requests

BASE = os.environ.get('PMS_URL', 'https://pms-web.ptscmc.com.vn').rstrip('/')
DATEFMT = 'dd-MM-yyyy'          # PMS localStorage DATE_FORMAT_CLIENT
S = requests.Session()
S.headers.update({'User-Agent': 'BB1-dashboard-refresh/1.0', 'Content-Type': 'application/json'})


def die(msg):
    print('::error::' + msg)
    sys.exit(1)


def find_jwt(o):
    if isinstance(o, str):
        return o if o.startswith('eyJ') and o.count('.') == 2 else None
    if isinstance(o, dict):
        for k in ('Token', 'token', 'AccessToken', 'accessToken'):
            if k in o and find_jwt(o[k]):
                return o[k]
        o = list(o.values())
    if isinstance(o, list):
        for v in o:
            t = find_jwt(v)
            if t:
                return t
    return None


def login():
    u, p = os.environ.get('PMS_USER'), os.environ.get('PMS_PASS')
    if not u or not p:
        die('PMS_USER / PMS_PASS secrets are not set')
    try:
        r = S.post(BASE + '/api/App/Login', json={'UserName': u, 'Password': p}, timeout=60)
    except requests.RequestException as e:
        die('PMS not reachable from GitHub: ' + type(e).__name__)
    if r.status_code != 200:
        die(f'PMS sign-in refused (HTTP {r.status_code}) - check the PMS_USER / PMS_PASS secrets')
    try:
        tok = find_jwt(r.json())
    except ValueError:
        tok = None
    if not tok:
        die('PMS sign-in answered without a token (password wrong, expired, or a second step is required)')
    print('::add-mask::' + tok)
    S.headers['Authorization'] = 'Bearer ' + tok
    S.headers['dateformat'] = DATEFMT


def col(f):
    return {'Field': f, 'Type': None, 'Label': f, 'Method': '', 'Methodvalue': 0, 'VisibleInExport': True}


def body(sort, cols):
    return {'PageSize': 200000, 'SkipRecords': 0, 'TakeRecords': 200000, 'CurrentPage': 1, 'SearchString': None,
            'IsGetData': True, 'IsWrapText': True, 'IsAdjustToContents': True, 'IsThemeStyle': True,
            'ColumnId': 'Id', 'SortColumns': [sort],
            'RulesDefault': {'Condition': 'AND', 'Field': None, 'Id': None, 'Input': None, 'Operator': None,
                             'Rules': [{'Condition': None, 'Field': 'FacilityCode', 'Id': None, 'Input': None,
                                        'Operator': 'In', 'Rules': None, 'Type': 'string', 'Value': 'CPP TOPSIDE'}],
                             'Type': None, 'Value': None},
            'RulesTool': None, 'DefaultValues': {'TagGroup': 'ExpandAll'}, 'Columns': [col(c) for c in cols]}


def get(path, sort, cols):
    for attempt in range(3):
        try:
            r = S.post(BASE + path, json=body(sort, cols), timeout=300)
            if r.status_code == 200:
                return r.json().get('data') or []
            err = f'HTTP {r.status_code}'
        except requests.RequestException as e:
            err = type(e).__name__
        time.sleep(10 * (attempt + 1))
    die(f'{path.rsplit("/", 1)[-1]} failed: {err}')


def ok(s):
    return isinstance(s, str) and s.startswith('CPPT-') and not s.startswith('CPPT-00')


def main(out):
    login()
    IC = ['SubSystemNo', 'SubSystemDescription', 'TagNo', 'TagDescription', 'DisciplineCode', 'CheckSheetType',
          'CompleteDate', 'PlanFinish', 'SubContractor']
    itr = [[r.get(k) for k in IC] for r in get('/api/PrecomChecksheet/LoadChecksheetOverviewSummary', 'SubSystemNo asc', IC)
           if r.get('TagNo') and ok(r.get('SubSystemNo'))]
    PC = ['SubSystemNo', 'PunchListNo', 'TagNo', 'Category', 'DefectDescription', 'ActionBy', 'DisciplineCode', 'Phase',
          'ExpectedClearanceDate', 'Status']
    pl_all = [r for r in get('/api/PrecomChecksheet/LoadPunchListSummary', 'SubSystemNo asc', PC)
              if r.get('PunchListNo') and ok(r.get('SubSystemNo'))]
    pl = [[(re.sub(r'\s+', ' ', str(r.get(k) or ''))[:200] if k == 'DefectDescription' else r.get(k)) for k in PC[:9]]
          for r in pl_all if str(r.get('Status')) == '0']
    CC = ['PrecomSubSystem', 'DisciplineCode', 'CertificateName', 'ActualFinishDate']
    ct = [[r.get(k) for k in CC] for r in get('/api/SystemCompletion/LoadCertificateListSummary', 'PrecomSubSystem asc', CC)
          if r.get('CertificateName') and ok(r.get('PrecomSubSystem'))]
    if not itr:
        die('PMS returned no checksheets - not publishing')
    at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
    data = {'source': 'BB1 PMS live', 'version': 1, 'at': at,
            'counts': {'checksheets': len(itr), 'punch_open': len(pl), 'punch_all': len(pl_all), 'certificates': len(ct)},
            'itr': itr, 'pl': pl, 'ct': ct}
    with open(out, 'w', encoding='utf8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    print('PMS pull OK:', json.dumps(data['counts']))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'live.json')
