# AGENTS.md

## Commands
- Use the venv interpreter on Windows: `.\.venv\Scripts\python.exe`. Do not assume `python` resolves correctly.
- Install deps: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`
- Install browser runtime once: `.\.venv\Scripts\python.exe -m playwright install chromium`
- Init DB: `.\.venv\Scripts\python.exe -m flask --app webapp init-db`
- Run web UI: `.\.venv\Scripts\python.exe webapp.py`
- Run CLI booking flow: `.\.venv\Scripts\python.exe 12306_auto.py -c config.yaml`
- Login-only smoke check: `.\.venv\Scripts\python.exe 12306_auto.py -c config.yaml --login-only`
- Fast syntax check used in this repo: `.\.venv\Scripts\python.exe -m py_compile webapp.py app\__init__.py app\web\routes.py`

## Architecture
- Two real entrypoints:
  - `webapp.py`: Flask admin UI on port `5000`
  - `12306_auto.py`: CLI wrapper around the shared automation runner
- Shared booking logic lives in `app/automation/runner.py`. Keep booking behavior there so web and CLI stay consistent.
- Web routes are thin in `app/web/routes.py`; persistence and request-building belong in `app/services/*`.
- Data model is small and local: `accounts`, `ticket_tasks`, `task_runs`, `system_locks` in `app/models/__init__.py`.

## Database And Storage
- Default DB is SQLite at `mytickets.db`. MySQL is optional via `DATABASE_URL`; do not assume MySQL is present.
- Runtime files are under `storage/` by default:
  - login state JSON under `storage/auth`
  - run logs under `storage/logs`
- `AccountService.default_storage_state_path()` derives per-account storage-state filenames from the username; preserve that behavior when changing account flows.

## Execution Model
- Manual task runs and login tests execute in background threads from `ExecutorService`; they are not queued workers or external jobs.
- Only one run is allowed at a time. `ExecutorService` enforces this with the `system_locks` row `lock_key = ticket_runner`.
- `webapp.py` runs Flask with `debug=True`; the reloader can create extra processes during local dev. Be careful when diagnosing duplicate execution.

## 12306 Flow Constraints
- This repo does autofill username/password, but it still expects manual completion of captcha/SMS/other 12306 checks and never auto-pays.
- The runner saves storage state only after it detects a real logged-in state. Do not reintroduce anonymous-cookie saves.
- Task status matters: only `ready` tasks can be triggered from the web UI.

## UI Conventions
- The admin UI is intentionally a left-sidebar, two-pane desktop console. Preserve the `?selected=<id>` pattern on `/accounts`, `/tasks`, and `/runs`; it drives the right-hand detail pane.
- `run_detail` is intentionally a redirect to `/runs?selected=<id>`. Keep the runs page as the single source of truth for run details.

## Verification Notes
- There is no automated test suite or lint config in the repo right now. Use focused `py_compile`, Flask test-client checks, or targeted manual route verification.
- After changing templates or routes, verify at least `/`, `/accounts`, `/tasks`, `/runs`, plus one `?selected=` detail view for each.
