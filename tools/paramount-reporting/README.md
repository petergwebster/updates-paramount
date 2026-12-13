# Paramount reporting refresh

Rebuilds the five Paramount workbooks from **live Supabase data** and pushes them to
ShareFile. Runs hourly on weekdays and on demand. No one opens Excel; no model refreshes.

## What it produces (into `/Shared Folders/PARAMOUNT REPORTING`)
- **Paramount COGS & Margin.xlsx** — P&L stacks, margin cuts, trend, pivot-ready Data tab
- **Paramount Inventory.xlsx** — live on-hand by location, open POs / in-transit, bolt size
- **Paramount Payroll.xlsx** — weekly + monthly actual labour by plant
- **Paramount Sales.xlsx** — WPI weekly (445 drill), customer monthly, best sellers, YoY
- **Paramount Production.xlsx** — produced yards by plant / colour, ground, labour

## Pipeline (`fetch_data.py` → builders → `sharefile_push.py`)
1. `fetch_data.py` pulls every input from Supabase (psycopg2) into `./data` as JSON + CSV.
   Logic mirrors the proven `v_*` views, so numbers match the dashboard.
2. `build_split.py`, `build_sales.py`, `build_prod.py` render the five `.xlsx` into `./out`.
3. `sharefile_push.py` uploads each file (overwrite = new version) to the ShareFile folder.

The GitHub Actions workflow (`.github/workflows/paramount-refresh.yml`) runs all three.

## Secrets (repo → Settings → Secrets and variables → Actions)
| Secret | What it is |
|---|---|
| `SUPABASE_DB_URL` | Supabase **Session pooler** connection string, left exactly as shown with the `[YOUR-DATABASE-PASSWORD]` placeholder still in it (Connect → Session pooler) |
| `SUPABASE_DB_PASSWORD` | the database password on its own (substituted into the URL at runtime, percent-encoded) |
| `SF_CLIENT_ID` / `SF_CLIENT_SECRET` | ShareFile "Paramount Reporting" API key |
| `SF_USERNAME` / `SF_PASSWORD` | ShareFile login the push signs in as |
| `SF_SUBDOMAIN` *(optional)* | defaults to `schumacher` |
| `SF_FOLDER_PATH` *(optional)* | defaults to `/Shared Folders/PARAMOUNT REPORTING` |

## Manual refresh ("did my LIFT fix land?")
Actions → **Paramount reporting refresh** → **Run workflow** → tick **Re-pull LIFT first**.
That triggers a full LIFT sync, waits for it, then rebuilds and pushes — the files reflect
the fix within a couple of minutes. Every run also attaches the workbooks as a downloadable
artifact, so you can check them without opening ShareFile.

## Notes
- The "Schu On Hand (P+W)" FOB/DDP tab is **not** in the live build — those per-item FOB/DDP
  figures come from the monthly Inventory Report, not a live feed. P+W on-hand is still fully
  covered on the On Hand and On-Hand Data tabs (filter by vendor).
- The schedule is a fixed UTC window, so in US summer (EDT) it shifts one hour earlier.
- Runs on the repo's default branch. Scheduled runs rely on the independent hourly LIFT sync
  for freshness; only the manual "Re-pull LIFT first" option forces a sync.
