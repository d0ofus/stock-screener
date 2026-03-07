"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { TradingViewChart } from "@/components/tradingview-chart";
import { api } from "@/lib/api";

function getErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "Request failed";
}

export default function TradingViewSyncPage() {
  const queryClient = useQueryClient();
  const [sourceName, setSourceName] = useState("US +3% Movers");
  const [sourceUrl, setSourceUrl] = useState("https://www.tradingview.com/watchlists/");
  const [targetWatchlistName, setTargetWatchlistName] = useState("TradingView US +3%");

  const [providerType, setProviderType] = useState<"webhook" | "imap" | "provider_api">("webhook");
  const [senderFilter, setSenderFilter] = useState("tradingview.com");
  const [subjectFilter, setSubjectFilter] = useState("TradingView Alert");
  const [emailEnabled, setEmailEnabled] = useState(true);

  const [eventSymbol, setEventSymbol] = useState("");
  const [eventSearch, setEventSearch] = useState("");
  const [sortBy, setSortBy] = useState("event_time");
  const [sortOrder, setSortOrder] = useState("desc");

  const sourcesQuery = useQuery({ queryKey: ["tv-watchlist-sources"], queryFn: api.listTradingViewWatchlistSources });
  const jobsQuery = useQuery({ queryKey: ["tv-sync-jobs"], queryFn: () => api.listTradingViewSyncJobs(50, 0) });
  const configQuery = useQuery({
    queryKey: ["tv-alert-email-config"],
    queryFn: api.getTradingViewAlertEmailConfig
  });
  const eventsQuery = useQuery({
    queryKey: ["tv-alert-events", eventSymbol, eventSearch, sortBy, sortOrder],
    queryFn: () =>
      api.listTradingViewAlertEvents({
        limit: 100,
        offset: 0,
        symbol: eventSymbol || undefined,
        search: eventSearch || undefined,
        sort_by: sortBy,
        sort_order: sortOrder
      })
  });

  const createSourceMutation = useMutation({
    mutationFn: () =>
      api.createTradingViewWatchlistSource({
        name: sourceName,
        url: sourceUrl,
        target_watchlist_name: targetWatchlistName,
        is_enabled: true
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["tv-watchlist-sources"] })
  });

  const deleteSourceMutation = useMutation({
    mutationFn: (sourceId: number) => api.deleteTradingViewWatchlistSource(sourceId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["tv-watchlist-sources"] })
  });

  const syncAllMutation = useMutation({
    mutationFn: api.syncAllTradingViewWatchlists,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["tv-sync-jobs"] });
      await queryClient.invalidateQueries({ queryKey: ["watchlists"] });
    }
  });

  const syncOneMutation = useMutation({
    mutationFn: (sourceId: number) => api.syncTradingViewWatchlistSource(sourceId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["tv-sync-jobs"] });
      await queryClient.invalidateQueries({ queryKey: ["watchlists"] });
    }
  });

  const saveConfigMutation = useMutation({
    mutationFn: () =>
      api.upsertTradingViewAlertEmailConfig({
        provider_type: providerType,
        name: "TradingView Alert Email Ingestion",
        is_enabled: emailEnabled,
        sender_allowlist: senderFilter
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        subject_contains: subjectFilter,
        polling_enabled: false
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["tv-alert-email-config"] })
  });

  const symbolsForCharts = useMemo(() => {
    const fromEvents = (eventsQuery.data?.rows ?? [])
      .map((event) => event.symbol)
      .filter((value): value is string => Boolean(value));
    return Array.from(new Set(fromEvents)).slice(0, 6);
  }, [eventsQuery.data?.rows]);

  const initialConfig = configQuery.data;
  const effectiveProviderType = initialConfig?.provider_type ?? providerType;

  return (
    <section className="stack">
      <div className="grid-2">
        <div className="card stack">
          <h2>Public Watchlists</h2>
          <label>
            Source Name
            <input value={sourceName} onChange={(event) => setSourceName(event.target.value)} />
          </label>
          <label>
            Public TradingView URL
            <input
              value={sourceUrl}
              onChange={(event) => setSourceUrl(event.target.value)}
              placeholder="https://www.tradingview.com/watchlists/..."
            />
          </label>
          <label>
            Target App Watchlist
            <input value={targetWatchlistName} onChange={(event) => setTargetWatchlistName(event.target.value)} />
          </label>
          <p className="muted">
            This is the watchlist name inside this app that will be created/updated with imported symbols from the
            public TradingView URL.
          </p>
          <div className="row">
            <button className="btn primary" onClick={() => createSourceMutation.mutate()} disabled={createSourceMutation.isPending}>
              {createSourceMutation.isPending ? "Saving..." : "Add Source"}
            </button>
            <button className="btn secondary" onClick={() => syncAllMutation.mutate()} disabled={syncAllMutation.isPending}>
              {syncAllMutation.isPending ? "Syncing..." : "Sync All Now"}
            </button>
          </div>
          {createSourceMutation.error ? <div className="badge danger">{getErrorMessage(createSourceMutation.error)}</div> : null}
          {syncAllMutation.error ? <div className="badge danger">{getErrorMessage(syncAllMutation.error)}</div> : null}

          <div className="stack">
            {(sourcesQuery.data ?? []).map((source) => (
              <div className="card stack" key={source.id}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <strong>{source.name}</strong>
                  <span className={`badge ${source.is_enabled ? "ok" : "warn"}`}>{source.is_enabled ? "enabled" : "disabled"}</span>
                </div>
                <span className="mono muted">{source.config_json.url}</span>
                <span className="muted">Target: {source.config_json.target_watchlist_name}</span>
                <div className="row">
                  <button className="btn secondary" onClick={() => syncOneMutation.mutate(source.id)} disabled={syncOneMutation.isPending}>
                    Sync Now
                  </button>
                  <button className="btn danger" onClick={() => deleteSourceMutation.mutate(source.id)} disabled={deleteSourceMutation.isPending}>
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card stack">
          <h2>Alert Email Ingestion</h2>
          <label>
            Provider Type
            <select value={effectiveProviderType} onChange={(event) => setProviderType(event.target.value as "webhook" | "imap" | "provider_api")}>
              <option value="webhook">webhook (recommended)</option>
              <option value="provider_api">provider_api</option>
              <option value="imap">imap</option>
            </select>
          </label>
          <label>
            Sender Allowlist (comma-separated)
            <input value={senderFilter} onChange={(event) => setSenderFilter(event.target.value)} />
          </label>
          <label>
            Subject Contains
            <input value={subjectFilter} onChange={(event) => setSubjectFilter(event.target.value)} />
          </label>
          <label className="row">
            <input type="checkbox" checked={emailEnabled} onChange={(event) => setEmailEnabled(event.target.checked)} style={{ width: 20 }} />
            Enabled
          </label>
          <button className="btn primary" onClick={() => saveConfigMutation.mutate()} disabled={saveConfigMutation.isPending}>
            {saveConfigMutation.isPending ? "Saving..." : "Save Email Config"}
          </button>
          {saveConfigMutation.error ? <div className="badge danger">{getErrorMessage(saveConfigMutation.error)}</div> : null}
          {configQuery.error ? <div className="badge danger">{getErrorMessage(configQuery.error)}</div> : null}
          <p className="muted">
            Webhook endpoint: <span className="mono">/tradingview/ingest/alert-email</span>
          </p>
        </div>
      </div>

      <div className="card stack">
        <h2>Recent Sync Jobs</h2>
        <div className="table-shell">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Type</th>
                <th>Status</th>
                <th>Total</th>
                <th>Imported</th>
                <th>Skipped</th>
                <th>Failed</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {(jobsQuery.data ?? []).map((job) => (
                <tr key={job.id}>
                  <td className="mono">{job.id}</td>
                  <td>{job.sync_type}</td>
                  <td>{job.status}</td>
                  <td>{job.items_total}</td>
                  <td>{job.items_imported}</td>
                  <td>{job.items_skipped}</td>
                  <td>{job.items_failed}</td>
                  <td>{new Date(job.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card stack">
        <h2>Imported Alert Events</h2>
        <div className="row" style={{ flexWrap: "wrap" }}>
          <input placeholder="Symbol" value={eventSymbol} onChange={(event) => setEventSymbol(event.target.value.toUpperCase())} />
          <input placeholder="Search message/subject" value={eventSearch} onChange={(event) => setEventSearch(event.target.value)} />
          <select value={sortBy} onChange={(event) => setSortBy(event.target.value)}>
            <option value="event_time">event_time</option>
            <option value="created_at">created_at</option>
            <option value="received_at">received_at</option>
          </select>
          <select value={sortOrder} onChange={(event) => setSortOrder(event.target.value)}>
            <option value="desc">desc</option>
            <option value="asc">asc</option>
          </select>
        </div>

        <div className="table-shell">
          <table>
            <thead>
              <tr>
                <th>Symbol</th>
                <th>Message</th>
                <th>Event Time</th>
                <th>Received</th>
                <th>Sender</th>
              </tr>
            </thead>
            <tbody>
              {(eventsQuery.data?.rows ?? []).map((row) => (
                <tr key={row.id}>
                  <td className="mono">{row.symbol || "-"}</td>
                  <td>{row.message || row.subject || "-"}</td>
                  <td>{row.event_time ? new Date(row.event_time).toLocaleString() : "-"}</td>
                  <td>{new Date(row.received_at).toLocaleString()}</td>
                  <td>{row.sender || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card stack">
        <h2>Multi-Chart View</h2>
        <p className="muted">Charts from the latest alert symbols.</p>
        <div className="chart-grid" style={{ gridTemplateColumns: "repeat(3, minmax(0, 1fr))" }}>
          {symbolsForCharts.map((symbol) => (
            <div key={symbol} className="card stack">
              <strong>{symbol}</strong>
              <TradingViewChart symbol={symbol} />
            </div>
          ))}
        </div>
        {!symbolsForCharts.length ? <span className="muted">No symbols available from imported alert events yet.</span> : null}
      </div>
    </section>
  );
}
