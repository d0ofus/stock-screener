# US Stock Scanner (TradingView Screener Core)

Full-stack scanner for US swing trading from Melbourne, using `tradingview-screener` + FastAPI + Next.js.

## Is Docker required?

No. Docker is not required for development or deployment.

What is required:
- Postgres
- Redis
- Backend API (`uvicorn`)
- Worker (`dramatiq`)
- Frontend (`next`)

Docker previously bundled these services, but this repo now runs locally without Docker defaults.

## Local setup (single command)

1. Install prerequisites
- Python 3.12+
- Node 20+
- PostgreSQL 16+ (or any recent version)
- Redis 7+ (or any recent version)

2. Start Postgres and Redis locally
- Create a database named `stock_scanner`.
- Keep defaults from `.env.example` unless your local credentials/ports differ.

3. From repo root, run:
```powershell
npm install
npm run dev
```

What `npm run dev` does:
- copies `.env.example` to `.env` if missing
- creates `backend/.venv` if missing
- installs backend Python deps (first run)
- installs frontend Node deps (if `frontend/node_modules` is missing)
- attempts to start local Postgres/Redis Windows services if present
- verifies Postgres (`:5432`) and Redis (`:6379`) are listening before launch
- starts API (`:8000`), worker, and frontend (`:3000`) together

4. Open UI
- Frontend: `http://localhost:3000`
- API docs: `http://localhost:8000/docs`

Authentication is optional in this app. By default, API routes fall back to a single local user when no token is provided.

## Deploying for production

Use the concrete production guide in `DEPLOYMENT.md`.

Recommended stack:
- frontend: Vercel Hobby
- backend API + worker: Oracle Cloud Always Free VM
- Postgres: Neon
- Redis: Upstash

This backend is not a fit for Vercel Functions as-is because it requires long-running worker processes.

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
- `frontend/app/tradingview/page.tsx`: TradingView Sync

## TradingView Sync

The TradingView Sync page automates public watchlist imports and TradingView alert-email ingestion without TradingView login.

- Public watchlist sync:
  - Configure one or more public TradingView watchlist URLs.
  - Set a target in-app watchlist name per source.
  - Run `Sync Now` for a single source or `Sync All Now` for all enabled sources.
  - Symbols are normalized and deduplicated per sync.
- Alert email ingestion:
  - Primary mode is webhook ingestion (`POST /tradingview/ingest/alert-email`).
  - Configure sender/subject filters to skip unrelated mail.
  - Raw payload is stored for auditability.
  - Events are deduped using a stable content hash.
- Sync visibility:
  - Recent sync jobs include status and imported/skipped/failed counters.
  - Imported alert events support filtering and sorting by event/import times.
- Multi-chart:
  - TradingView embedded chart widgets are shown for recent imported symbols.

### Recommended Email Setup

- Use a dedicated inbox or inbound provider endpoint for TradingView alerts only.
- Forward/provider should POST parsed email payload JSON to:
  - `POST /tradingview/ingest/alert-email`
- Keep source filters strict (`sender_allowlist`, `subject_contains`) for clean ingestion.

### Config Notes

- `ENABLE_TRADINGVIEW_SYNC=true` enables the feature routes.
- `TRADINGVIEW_WATCHLIST_SYNC_INTERVAL_MINUTES=30` reserved for worker scheduling.
- `TRADINGVIEW_ALERT_EMAIL_POLL_INTERVAL_MINUTES=1` reserved for polling mode (not implemented in v1).

This implementation intentionally avoids TradingView account login, credential storage, and browser automation.
