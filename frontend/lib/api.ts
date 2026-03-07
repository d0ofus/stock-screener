import {
  MetaFields,
  Preset,
  ScanResultsPage,
  ScanRun,
  TradingViewAlertEmailConfig,
  TradingViewAlertEventsPage,
  TradingViewSyncJob,
  TradingViewWatchlistSource,
  Watchlist
} from "@/lib/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("scanner_token");
}

export function setToken(token: string): void {
  localStorage.setItem("scanner_token", token);
}

export function clearToken(): void {
  localStorage.removeItem("scanner_token");
}

async function parseError(response: Response): Promise<string> {
  const body = await response.text();
  if (!body) return `Request failed: ${response.status}`;

  try {
    const parsed = JSON.parse(body) as { detail?: unknown };
    if (typeof parsed.detail === "string") return parsed.detail;
    if (Array.isArray(parsed.detail)) {
      return parsed.detail.map((item) => (typeof item === "string" ? item : JSON.stringify(item))).join("; ");
    }
  } catch {
    // Fall through to raw body when response is not JSON.
  }
  return body;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const headers = new Headers(init?.headers ?? {});
  headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_URL}${path}`, { ...init, headers, cache: "no-store" });
  if (!response.ok) {
    if (response.status === 404 && path.startsWith("/tradingview")) {
      throw new Error(
        "TradingView Sync API was not found on the backend. Deploy the latest backend and verify NEXT_PUBLIC_API_URL points to it."
      );
    }
    throw new Error(await parseError(response));
  }
  return response.json() as Promise<T>;
}

export const api = {
  register(email: string, password: string) {
    return request<{ access_token: string }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password })
    });
  },
  login(email: string, password: string) {
    return request<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password })
    });
  },
  me() {
    return request<{ id: number; email: string }>("/auth/me");
  },
  fields() {
    return request<MetaFields>("/meta/fields");
  },
  session(timezoneName: string) {
    return request<Record<string, unknown>>(`/meta/session?timezone_name=${encodeURIComponent(timezoneName)}`);
  },
  listPresets() {
    return request<Preset[]>("/presets");
  },
  createPreset(payload: Record<string, unknown>) {
    return request<Preset>("/presets", { method: "POST", body: JSON.stringify(payload) });
  },
  updatePreset(id: number, payload: Record<string, unknown>) {
    return request<Preset>(`/presets/${id}`, { method: "PUT", body: JSON.stringify(payload) });
  },
  deletePreset(id: number) {
    return request<{ ok: boolean }>(`/presets/${id}`, { method: "DELETE" });
  },
  runScan(presetId: number, forceRefresh = false) {
    return request<ScanRun>("/scans/run", {
      method: "POST",
      body: JSON.stringify({ preset_id: presetId, force_refresh: forceRefresh })
    });
  },
  runBatch(presetIds: number[], intersectionMinHits?: number) {
    return request<ScanRun>("/scans/batch", {
      method: "POST",
      body: JSON.stringify({ preset_ids: presetIds, intersection_min_hits: intersectionMinHits ?? null })
    });
  },
  getScan(scanId: number) {
    return request<ScanRun>(`/scans/${scanId}`);
  },
  recentScans() {
    return request<ScanRun[]>("/scans/recent");
  },
  scanResults(scanId: number, cursor = 0, limit = 250, dataset = "rows") {
    return request<ScanResultsPage>(
      `/scans/${scanId}/results?cursor=${cursor}&limit=${limit}&dataset=${encodeURIComponent(dataset)}`
    );
  },
  listWatchlists() {
    return request<Watchlist[]>("/watchlists");
  },
  createWatchlist(name: string, notes?: string) {
    return request<Watchlist>("/watchlists", {
      method: "POST",
      body: JSON.stringify({ name, notes: notes ?? null })
    });
  },
  addWatchlistItems(watchlistId: number, items: Array<Record<string, unknown>>) {
    return request(`/watchlists/${watchlistId}/items`, {
      method: "POST",
      body: JSON.stringify({ items })
    });
  },
  export(payload: Record<string, unknown>) {
    return request<{ filename: string; row_count: number; csv: string; clipboard_text: string }>("/export", {
      method: "POST",
      body: JSON.stringify(payload)
    });
  },
  listTradingViewWatchlistSources() {
    return request<TradingViewWatchlistSource[]>("/tradingview/watchlist-sources");
  },
  createTradingViewWatchlistSource(payload: {
    name: string;
    url: string;
    target_watchlist_name: string;
    is_enabled: boolean;
  }) {
    return request<TradingViewWatchlistSource>("/tradingview/watchlist-sources", {
      method: "POST",
      body: JSON.stringify(payload)
    });
  },
  updateTradingViewWatchlistSource(
    sourceId: number,
    payload: Partial<{ name: string; url: string; target_watchlist_name: string; is_enabled: boolean }>
  ) {
    return request<TradingViewWatchlistSource>(`/tradingview/watchlist-sources/${sourceId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    });
  },
  deleteTradingViewWatchlistSource(sourceId: number) {
    return request<{ ok: boolean }>(`/tradingview/watchlist-sources/${sourceId}`, { method: "DELETE" });
  },
  syncAllTradingViewWatchlists() {
    return request<{ results: Array<Record<string, unknown>>; count: number }>("/tradingview/sync/watchlists", {
      method: "POST"
    });
  },
  syncTradingViewWatchlistSource(sourceId: number) {
    return request<Record<string, unknown>>(`/tradingview/sync/watchlists/${sourceId}`, { method: "POST" });
  },
  getTradingViewAlertEmailConfig() {
    return request<TradingViewAlertEmailConfig>("/tradingview/alert-email-config");
  },
  upsertTradingViewAlertEmailConfig(payload: {
    provider_type: "webhook" | "provider_api" | "imap";
    name: string;
    is_enabled: boolean;
    sender_allowlist: string[];
    subject_contains: string;
    polling_enabled: boolean;
  }) {
    return request<TradingViewAlertEmailConfig>("/tradingview/alert-email-config", {
      method: "POST",
      body: JSON.stringify(payload)
    });
  },
  listTradingViewSyncJobs(limit = 50, offset = 0) {
    return request<TradingViewSyncJob[]>(`/tradingview/sync-jobs?limit=${limit}&offset=${offset}`);
  },
  listTradingViewAlertEvents(params: {
    limit?: number;
    offset?: number;
    symbol?: string;
    search?: string;
    source?: string;
    date_from?: string;
    date_to?: string;
    sort_by?: string;
    sort_order?: string;
  }) {
    const search = new URLSearchParams();
    if (params.limit !== undefined) search.set("limit", String(params.limit));
    if (params.offset !== undefined) search.set("offset", String(params.offset));
    if (params.symbol) search.set("symbol", params.symbol);
    if (params.search) search.set("search", params.search);
    if (params.source) search.set("source", params.source);
    if (params.date_from) search.set("date_from", params.date_from);
    if (params.date_to) search.set("date_to", params.date_to);
    if (params.sort_by) search.set("sort_by", params.sort_by);
    if (params.sort_order) search.set("sort_order", params.sort_order);
    return request<TradingViewAlertEventsPage>(`/tradingview/alert-events?${search.toString()}`);
  }
};

export function scanEventsUrl(scanId: number): string {
  const token = getToken();
  const params = new URLSearchParams();
  if (token) params.set("token", token);
  return `${API_URL}/scans/${scanId}/events?${params.toString()}`;
}

