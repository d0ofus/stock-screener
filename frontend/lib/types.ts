export type LogicType = "ALL" | "ANY";
export type OperatorType = "eq" | "ne" | "gt" | "gte" | "lt" | "lte" | "between" | "in";

export interface FilterCondition {
  field: string;
  op: OperatorType;
  value: string | number | Array<string | number>;
  value_to?: string | number | null;
}

export interface FilterGroup {
  logic: LogicType;
  conditions: FilterCondition[];
  groups: FilterGroup[];
}

export interface SortRule {
  field: string;
  direction: "asc" | "desc";
}

export interface PostFilter {
  key: "close_within_pct_52w_high" | "rvol_gte" | "adr_pct_gte" | "gap_pct_gte";
  value: number;
}

export interface Preset {
  id: number;
  user_id: number;
  name: string;
  description?: string | null;
  universe: Record<string, unknown>;
  columns: string[];
  filters: FilterGroup;
  sorts: SortRule[];
  post_filters: PostFilter[];
  created_at: string;
  updated_at: string;
}

export interface ScanRun {
  id: number;
  kind: "single" | "batch";
  status: "queued" | "running" | "completed" | "failed";
  preset_id: number | null;
  preset_ids: number[] | null;
  started_at: string;
  finished_at: string | null;
  row_count: number;
  progress: number;
  error_message: string | null;
}

export interface ScanResultsPage {
  scan_id: number;
  status: string;
  dataset: "rows" | "union" | "intersection";
  rows: Record<string, unknown>[];
  next_cursor: number | null;
  total: number;
}

export interface Watchlist {
  id: number;
  name: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
  items: WatchlistItem[];
}

export interface WatchlistItem {
  id: number;
  ticker: string;
  company_name: string | null;
  exchange: string | null;
  tags: string[];
  created_at: string;
}

export interface MetaFields {
  fields: string[];
  operators: Record<string, OperatorType[]>;
  default_columns: string[];
  universes: { id: string; label: string; include_etfs: boolean }[];
}

export interface TradingViewWatchlistSource {
  id: number;
  source_type: string;
  name: string;
  is_enabled: boolean;
  config_json: {
    url?: string;
    target_watchlist_name?: string;
    [key: string]: unknown;
  };
  created_at: string;
  updated_at: string;
}

export interface TradingViewAlertEmailConfig {
  id: number | null;
  source_type: string;
  name: string;
  is_enabled: boolean;
  provider_type: "webhook" | "provider_api" | "imap";
  sender_allowlist: string[];
  subject_contains: string;
  polling_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface TradingViewSyncJob {
  id: number;
  source_id: number | null;
  sync_type: string;
  status: string;
  filename: string | null;
  items_total: number;
  items_imported: number;
  items_updated: number;
  items_skipped: number;
  items_duplicated: number;
  items_failed: number;
  error_message: string | null;
  details_json: Record<string, unknown> | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface TradingViewAlertEvent {
  id: number;
  source: string;
  source_id: number | null;
  event_hash: string;
  symbol: string | null;
  message: string | null;
  event_time: string | null;
  sender: string | null;
  subject: string | null;
  content_type: string | null;
  sync_job_id: number | null;
  received_at: string;
  created_at: string;
}

export interface TradingViewAlertEventsPage {
  total: number;
  limit: number;
  offset: number;
  rows: TradingViewAlertEvent[];
}
