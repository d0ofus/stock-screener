"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ResultsTable } from "@/components/results-table";
import { TradingViewChart } from "@/components/tradingview-chart";
import { api, getToken, scanEventsUrl } from "@/lib/api";
import { Watchlist } from "@/lib/types";

interface ProgressEventPayload {
  status: string;
  progress: number;
  message?: string;
  row_count?: number;
}

export default function ResultsPage() {
  const params = useParams<{ scanId: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const scanId = Number(params.scanId);
  const [dataset, setDataset] = useState<"rows" | "union" | "intersection">("rows");
  const [selectedRow, setSelectedRow] = useState<Record<string, unknown> | null>(null);
  const [progressEvent, setProgressEvent] = useState<ProgressEventPayload | null>(null);
  const [watchlistId, setWatchlistId] = useState<number | null>(null);
  const [intersectionMinHits, setIntersectionMinHits] = useState(2);

  const scanQuery = useQuery({
    queryKey: ["scan", scanId],
    queryFn: () => api.getScan(scanId),
    refetchInterval: (query) => (query.state.data?.status === "running" || query.state.data?.status === "queued" ? 2500 : false)
  });
  const rowsQuery = useQuery({
    queryKey: ["scan-results", scanId, dataset],
    queryFn: () => api.scanResults(scanId, 0, 5000, dataset),
    refetchInterval: (query) => (query.state.data?.status === "running" || query.state.data?.status === "queued" ? 2500 : false)
  });
  const watchlistsQuery = useQuery({
    queryKey: ["watchlists"],
    queryFn: api.listWatchlists
  });

  const rows = rowsQuery.data?.rows ?? [];
  const selectedTicker = String(selectedRow?.ticker ?? rows[0]?.ticker ?? "");

  useEffect(() => {
    if (!rows.length) return;
    if (!selectedRow) setSelectedRow(rows[0]);
  }, [rows, selectedRow]);

  useEffect(() => {
    if (!Number.isFinite(scanId)) return;
    if (!getToken()) return;
    const eventSource = new EventSource(scanEventsUrl(scanId));
    eventSource.onmessage = (event) => {
      const parsed = JSON.parse(event.data) as ProgressEventPayload;
      setProgressEvent(parsed);
      if (parsed.status === "completed" || parsed.status === "failed") {
        queryClient.invalidateQueries({ queryKey: ["scan", scanId] });
        queryClient.invalidateQueries({ queryKey: ["scan-results", scanId, dataset] });
        eventSource.close();
      }
    };
    return () => eventSource.close();
  }, [scanId, queryClient, dataset]);

  const createWatchlistMutation = useMutation({
    mutationFn: (name: string) => api.createWatchlist(name),
    onSuccess: (watchlist) => {
      setWatchlistId(watchlist.id);
      queryClient.invalidateQueries({ queryKey: ["watchlists"] });
    }
  });

  const addWatchlistMutation = useMutation({
    mutationFn: (payload: { watchlistId: number; items: Array<Record<string, unknown>> }) =>
      api.addWatchlistItems(payload.watchlistId, payload.items),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["watchlists"] })
  });

  const exportMutation = useMutation({
    mutationFn: () =>
      api.export({
        scan_id: scanId,
        mode: dataset === "intersection" ? "intersection" : "union",
        export_type: "tickers_selected_columns",
        columns: ["ticker", "name", "exchange", "close", "volume", "scan_hits"]
      }),
    onSuccess: (result) => {
      navigator.clipboard.writeText(result.clipboard_text);
      const blob = new Blob([result.csv], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = result.filename;
      anchor.click();
      URL.revokeObjectURL(url);
    }
  });

  const scan = scanQuery.data;
  const watchlists: Watchlist[] = watchlistsQuery.data ?? [];
  const inferredWatchlistId = watchlistId ?? watchlists[0]?.id ?? null;
  const statusText = progressEvent?.status ?? scan?.status ?? "unknown";
  const progressValue = Math.round((progressEvent?.progress ?? scan?.progress ?? 0) * 100);

  const metricEntries = useMemo(() => {
    if (!selectedRow) return [];
    return Object.entries(selectedRow).filter(([key]) =>
      [
        "close",
        "volume",
        "rvol",
        "adr_pct",
        "gap_pct",
        "pct_from_ema20",
        "pct_from_sma50",
        "pct_from_sma200",
        "position_52w_pct",
        "scan_hits"
      ].includes(key)
    );
  }, [selectedRow]);

  return (
    <section className="stack">
      <div className="card">
        <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
          <div className="row">
            <h2>Scan #{scanId}</h2>
            <span className={`badge ${statusText === "failed" ? "danger" : statusText === "completed" ? "ok" : "warn"}`}>
              {statusText} {progressValue}%
            </span>
            {progressEvent?.message ? <span className="muted">{progressEvent.message}</span> : null}
          </div>
          <div className="row">
            {scan?.kind === "batch" ? (
              <>
                <select value={dataset} onChange={(event) => setDataset(event.target.value as "union" | "intersection")}>
                  <option value="union">Union</option>
                  <option value="intersection">Intersection</option>
                </select>
                <input
                  type="number"
                  value={intersectionMinHits}
                  onChange={(event) => setIntersectionMinHits(Number(event.target.value))}
                  style={{ width: 100 }}
                  title="intersection min hits"
                />
              </>
            ) : null}
            <button className="btn secondary" onClick={() => exportMutation.mutate()}>
              Export CSV + Copy
            </button>
            <button
              className="btn ghost"
              onClick={() => {
                const tickers = rows.slice(0, 16).map((row) => String(row.ticker ?? ""));
                router.push(`/grid?tickers=${encodeURIComponent(tickers.join(","))}`);
              }}
            >
              Open Chart Grid
            </button>
          </div>
        </div>
      </div>

      <section className="grid-2">
        <div className="card stack">
          <h3>Results ({rowsQuery.data?.total ?? 0})</h3>
          <ResultsTable rows={rows} selectedTicker={selectedTicker} onSelectRow={setSelectedRow} />
          <div className="row">
            <select
              value={inferredWatchlistId ?? ""}
              onChange={(event) => setWatchlistId(Number(event.target.value))}
            >
              <option value="">Select watchlist</option>
              {watchlists.map((watchlist) => (
                <option value={watchlist.id} key={watchlist.id}>
                  {watchlist.name}
                </option>
              ))}
            </select>
            <button
              className="btn ghost"
              onClick={() => createWatchlistMutation.mutate(`Batch ${scanId}`)}
            >
              New Watchlist
            </button>
            <button
              className="btn primary"
              disabled={!inferredWatchlistId}
              onClick={() =>
                addWatchlistMutation.mutate({
                  watchlistId: inferredWatchlistId!,
                  items: rows.map((row) => ({
                    ticker: String(row.ticker ?? "").toUpperCase(),
                    company_name: String(row.name ?? ""),
                    exchange: String(row.exchange ?? "")
                  }))
                })
              }
            >
              Save Union to Watchlist
            </button>
          </div>
          <div className="row">
            <Link className="btn ghost" href="/">
              Back Dashboard
            </Link>
          </div>
        </div>

        <div className="card stack">
          <h3>Chart Panel: {selectedTicker || "-"}</h3>
          {selectedTicker ? <TradingViewChart symbol={selectedTicker} /> : null}
          <div className="stack">
            {metricEntries.map(([key, value]) => (
              <div key={key} className="row" style={{ justifyContent: "space-between" }}>
                <span className="muted">{key}</span>
                <span className="mono">{String(value)}</span>
              </div>
            ))}
          </div>
        </div>
      </section>
    </section>
  );
}
