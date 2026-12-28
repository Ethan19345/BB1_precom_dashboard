# BB1 Weekly Dashboard – published from PC data

The page is built from data on the user's PC: the weekly dashboard and the newest PMS bookmark file
(Downloads\BB1 PMS live *.json), sealed and pushed here; every push republishes it on GitHub Pages as a
passphrase-protected page. **No readable project data is stored in this repository.**

| Path | What |
|---|---|
| `base/dashboard.sealed` | weekly dashboard (from the Mr. Hai report), encrypted with `keys/base_public.pem` |
| `tools/bb1crypt.py` | seal the weekly dashboard / build the encrypted page |
| `tools/loader.html` | passphrase page that opens the dashboard in the browser |
| `tools/template.html` | page code (no data): the workflow takes the page code from here and only the data blocks from `base/dashboard.sealed`, so page fixes go online without a new weekly build |
| `base/database.sealed` | daily CPP database zip; its newest CCDAC-Walkdown snapshot gives the CC-DAC status used for the CC-DAC Plan remark |
| `base/lqp_live.sealed` | newest LQP PMS file (LQ TOPSIDE), sealed; uploaded daily |
| `base/lqp_base.sealed` | LQP schedule dates, issues and document status (zip), sealed; changes only when these change |
| `base/priority.sealed` | priority packages shown in the CC-DAC Plan remark, sealed |
| `base/leaktest.sealed` | Leak Test page: progress, test dates, handover issues from the leak test Google Sheet, made by `tools/leaktest.py`, sealed |
| `base/ftphist.sealed` | FTP progress per day (CPP, LQP) for the actual FTP line of the rundown, from `tools/ftphist.py`, sealed |
| `base/edits.sealed` | saved dashboard edits (comments, dates) shown to every viewer, merged by `tools/mergeedits.py`, sealed |
| `base/mdr.sealed` | FTP returned code / IVS status (CPP + LQP) from the Master Document Register, made by `tools/mdrstat.py`, sealed |
| `tools/lqp.py` | builds the LQP module data at every publish |
| `.github/workflows/refresh.yml` | schedule (every 4 h), manual "Run workflow", and run on every new weekly dashboard |

## Secrets (Settings → Secrets and variables → Actions)
| Name | Value |
|---|---|
| `DASH_PASS` | passphrase viewers type to open the dashboard (≥ 8 characters) |
| `BASE_PRIVATE_KEY` | full text of `BASE_PRIVATE_KEY.txt` (including the BEGIN/END lines) |

## Pages
Settings → Pages → Build and deployment → Source: **GitHub Actions**.
The page address is shown there (`https://<user>.github.io/<repo>/`).

## Weekly update
After the weekly report run, the new dashboard is sealed and pushed:
`python tools/bb1crypt.py seal "BB1 Weekly Dashboard.html" keys/base_public.pem base/dashboard.sealed`
The push starts the workflow, so the page shows the new week straight away.

## If a run fails
Actions tab → the red run → step "Pull PMS data" says why (sign-in refused, PMS not reachable, …).
The page keeps the last good data until the next successful run. GitHub e-mails failed runs to the repo owner.
