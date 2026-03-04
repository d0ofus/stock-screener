import { MetaFields, Preset, ScanResultsPage, ScanRun, Watchlist } from "@/lib/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const headers = new Headers(init?.headers ?? {});
  headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_URL}${path}`, { ...init, headers, cache: "no-store" });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed: ${response.status}`);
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
  }
};

export function scanEventsUrl(scanId: number): string {
  const token = getToken();
  const params = new URLSearchParams();
  if (token) params.set("token", token);
  return `${API_URL}/scans/${scanId}/events?${params.toString()}`;
}

