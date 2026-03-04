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
