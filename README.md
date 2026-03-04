# US Stock Scanner (TradingView Screener Core)

Full-stack scanner for US swing trading from Melbourne, using `tradingview-screener` + FastAPI + Next.js.

## What this includes

- Preset Builder with:
  - searchable TradingView field picker
  - operator validation by field
  - top-level + nested `ALL/ANY` groups
  - column selection, sorting, local post-filters
- Fast scan pipeline:
  - background jobs with Dramatiq + Redis
  - cache keying by preset hash + time bucket
  - progress events over SSE
  - paged result API
- Results workflow:
  - table + row selection
  - right-side TradingView chart panel
  - derived metrics (`ADR%`, `RVOL`, `gap%`, `% from MAs`, `52w position`)
- Batch scanning:
  - union unique tickers
  - intersection by min hits
  - CSV export + clipboard payload
  - save union into watchlists
- Multi-chart grid page:
  - 2x2 / 3x3 / 4x4
  - load from scan results, watchlist, or query-string tickers
- Extras:
  - timezone/session status (`Australia/Melbourne` and `US/Eastern`)
  - watchlists
  - ticker notes API
  - simple alerts API
  - sample seeded presets

## Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy async, Postgres, Redis, Dramatiq, `tradingview-screener`, Polars
- Frontend: Next.js (App Router), TypeScript, TanStack Query, TanStack Table
- Infra: Docker Compose

## Quick start

1. Copy env:
   - `cp .env.example .env` (or create manually on Windows)
2. Start all services:
   - `docker compose up --build`
3. Open:
   - Frontend: `http://localhost:3000`
   - API docs: `http://localhost:8000/docs`

Default single-user mode (from `.env.example`):
- email: `trader@example.com`
- password: `password123`

## Repo structure

- `backend/app/main.py`: FastAPI app and startup
- `backend/app/tasks.py`: Dramatiq scan workers
- `backend/app/services/tradingview_client.py`: paginated TradingView scanning + retries
- `backend/app/services/preset_logic.py`: validation and local filter logic
- `backend/app/services/batch_ops.py`: union/intersection
- `frontend/app/page.tsx`: dashboard
- `frontend/app/presets/page.tsx`: preset builder
- `frontend/app/results/[scanId]/page.tsx`: results + chart panel
- `frontend/app/grid/page.tsx`: multi-chart grid
- `frontend/app/watchlists/page.tsx`: watchlists

## Key API endpoints

- Auth: `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`
- Presets: `GET/POST /presets`, `GET/PUT/DELETE /presets/{id}`
- Scans:
  - `POST /scans/run`
  - `POST /scans/batch`
  - `GET /scans/{scan_id}/results?cursor=...`
  - `GET /scans/{scan_id}/events`
- Watchlists: `GET/POST /watchlists`, `POST /watchlists/{id}/items`
- Export: `POST /export`
- Notes: `GET/POST/PUT/DELETE /notes`
- Alerts: `GET/POST/PUT/DELETE /alerts`

## Tests

Backend tests included for:
- preset serialization/hash stability and required result shape fields
- union/intersection behavior
- cache round-trip behavior

Run:
- `cd backend && pytest`

## Tradeoffs made

- OR-heavy/nested filter groups are supported in the UI and locally, while server-side pushdown is used only when safely translatable to TradingView query primitives.
- Result streaming focuses on progressive preview + scan progress via SSE; full result set is persisted once completed.
- Alerts are CRUD-ready but delivery is in-app groundwork only (email/webhook not added yet).

