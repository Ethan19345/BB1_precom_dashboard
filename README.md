# BB1 Weekly Dashboard – auto refresh from PMS

Every 4 hours GitHub Actions signs in to PMS, pulls the CPP Topsides checksheets, open punch list and
certificates, merges them into the weekly dashboard and publishes it on GitHub Pages as a
passphrase-protected page. **No readable project data is stored in this repository.**

| Path | What |
|---|---|
| `base/dashboard.sealed` | weekly dashboard (from the Mr. Hai report), encrypted with `keys/base_public.pem` |
| `tools/pmspull.py` | PMS pull (same data as the dashboard bookmark) |
| `tools/bb1crypt.py` | seal the weekly dashboard / build the encrypted page |
| `tools/loader.html` | passphrase page that opens the dashboard in the browser |
| `.github/workflows/refresh.yml` | schedule (every 4 h), manual "Run workflow", and run on every new weekly dashboard |

## Secrets (Settings → Secrets and variables → Actions)
| Name | Value |
|---|---|
| `PMS_USER` | PMS user name |
| `PMS_PASS` | PMS password (update it here whenever you change it in PMS) |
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
