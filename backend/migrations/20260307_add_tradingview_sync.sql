-- Manual SQL migration for TradingView sync domain models.
-- Not auto-applied in this repo; backend currently uses SQLAlchemy create_all on startup.

CREATE TABLE IF NOT EXISTS tradingview_sync_sources (
  id SERIAL PRIMARY KEY,
  source_type VARCHAR(64) NOT NULL,
  name VARCHAR(255) NOT NULL,
  is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  config_json JSON NOT NULL DEFAULT '{}'::json,
  created_at TIMESTAMPTZ NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tradingview_sync_sources_source_type ON tradingview_sync_sources(source_type);

CREATE TABLE IF NOT EXISTS tradingview_sync_jobs (
  id SERIAL PRIMARY KEY,
  source_id INTEGER NULL REFERENCES tradingview_sync_sources(id) ON DELETE SET NULL,
  sync_type VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL,
  filename VARCHAR(255) NULL,
  items_total INTEGER NOT NULL DEFAULT 0,
  items_imported INTEGER NOT NULL DEFAULT 0,
  items_updated INTEGER NOT NULL DEFAULT 0,
  items_skipped INTEGER NOT NULL DEFAULT 0,
  items_duplicated INTEGER NOT NULL DEFAULT 0,
  items_failed INTEGER NOT NULL DEFAULT 0,
  error_message TEXT NULL,
  details_json JSON NULL,
  started_at TIMESTAMPTZ NULL,
  finished_at TIMESTAMPTZ NULL,
  created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tradingview_sync_jobs_source_id ON tradingview_sync_jobs(source_id);
CREATE INDEX IF NOT EXISTS ix_tradingview_sync_jobs_created_at ON tradingview_sync_jobs(created_at);

CREATE TABLE IF NOT EXISTS tradingview_alert_events (
  id SERIAL PRIMARY KEY,
  source VARCHAR(64) NOT NULL,
  source_id INTEGER NULL REFERENCES tradingview_sync_sources(id) ON DELETE SET NULL,
  event_hash VARCHAR(128) NOT NULL UNIQUE,
  symbol VARCHAR(64) NULL,
  message TEXT NULL,
  event_time TIMESTAMPTZ NULL,
  sender VARCHAR(320) NULL,
  subject VARCHAR(500) NULL,
  payload_raw TEXT NULL,
  content_type VARCHAR(64) NULL,
  sync_job_id INTEGER NULL REFERENCES tradingview_sync_jobs(id) ON DELETE SET NULL,
  received_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tradingview_alert_events_symbol ON tradingview_alert_events(symbol);
CREATE INDEX IF NOT EXISTS ix_tradingview_alert_events_event_time ON tradingview_alert_events(event_time);

CREATE TABLE IF NOT EXISTS tradingview_watchlist_sync_items (
  id SERIAL PRIMARY KEY,
  sync_job_id INTEGER NOT NULL REFERENCES tradingview_sync_jobs(id) ON DELETE CASCADE,
  raw_value TEXT NOT NULL,
  normalized_symbol VARCHAR(64) NULL,
  status VARCHAR(32) NOT NULL,
  error TEXT NULL,
  created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tradingview_watchlist_sync_items_sync_job_id ON tradingview_watchlist_sync_items(sync_job_id);
