"use client";

import { useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { TradingViewChart } from "@/components/tradingview-chart";
import { api } from "@/lib/api";

function parseTickers(raw: string | null): string[] {
  if (!raw) return [];
  return raw
    .split(",")
    .map((item) => item.trim().toUpperCase())
    .filter(Boolean);
}

export default function GridPage() {
  const params = useSearchParams();
  const scanId = Number(params.get("scanId"));
  const watchlistId = Number(params.get("watchlistId"));
  const [gridSize, setGridSize] = useState<2 | 3 | 4>(2);
  const [focusTicker, setFocusTicker] = useState<string | null>(null);

  const scanRowsQuery = useQuery({
    queryKey: ["grid-scan", scanId],
    queryFn: () => api.scanResults(scanId, 0, 5000, "union"),
    enabled: Number.isFinite(scanId) && scanId > 0
  });
  const watchlistsQuery = useQuery({
    queryKey: ["watchlists-grid"],
    queryFn: api.listWatchlists,
    enabled: Number.isFinite(watchlistId) && watchlistId > 0
  });

  const parsedTickers = parseTickers(params.get("tickers"));
  const tickers = useMemo(() => {
    if (parsedTickers.length) return parsedTickers;
    if (scanRowsQuery.data?.rows?.length) return scanRowsQuery.data.rows.map((row) => String(row.ticker ?? ""));
    const selected = watchlistsQuery.data?.find((watchlist) => watchlist.id === watchlistId);
    if (selected?.items?.length) return selected.items.map((item) => item.ticker);
    return [];
  }, [parsedTickers, scanRowsQuery.data?.rows, watchlistsQuery.data, watchlistId]);

  const maxTiles = gridSize * gridSize;
  const rendered = tickers.slice(0, maxTiles);
  const focused = focusTicker ?? rendered[0] ?? null;

  return (
    <section className="grid-page">
      <div className="card row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
        <h2>Chart Grid</h2>
        <div className="row">
          <select value={gridSize} onChange={(event) => setGridSize(Number(event.target.value) as 2 | 3 | 4)}>
            <option value={2}>2x2</option>
            <option value={3}>3x3</option>
            <option value={4}>4x4</option>
          </select>
          <span className="muted">Showing {rendered.length} symbols</span>
        </div>
      </div>

      <div
        className="chart-grid"
        style={{
          gridTemplateColumns: `repeat(${gridSize}, minmax(0, 1fr))`
        }}
      >
        {rendered.map((ticker) => (
          <div className="card stack" key={ticker}>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <strong>{ticker}</strong>
              <button className="btn ghost" onClick={() => setFocusTicker(ticker)}>
                Focus
              </button>
            </div>
            <TradingViewChart symbol={ticker} />
          </div>
        ))}
      </div>

      {focused ? (
        <div className="card stack">
          <h3>Focused: {focused}</h3>
          <TradingViewChart symbol={focused} interval="60" />
        </div>
      ) : null}
    </section>
  );
}

