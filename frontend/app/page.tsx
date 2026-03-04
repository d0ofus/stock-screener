"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { SessionBadge } from "@/components/session-badge";
import { api } from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [selectedPresetIds, setSelectedPresetIds] = useState<number[]>([]);
  const [timezoneName, setTimezoneName] = useState("Australia/Melbourne");
  const [autoRefreshSeconds, setAutoRefreshSeconds] = useState(0);

  const presetsQuery = useQuery({
    queryKey: ["presets"],
    queryFn: api.listPresets
  });
  const scansQuery = useQuery({
    queryKey: ["recent-scans"],
    queryFn: api.recentScans,
    refetchInterval: autoRefreshSeconds > 0 ? autoRefreshSeconds * 1000 : false
  });

  const runScanMutation = useMutation({
    mutationFn: (presetId: number) => api.runScan(presetId),
    onSuccess: (scan) => {
      queryClient.invalidateQueries({ queryKey: ["recent-scans"] });
      router.push(`/results/${scan.id}`);
    }
  });

  const runBatchMutation = useMutation({
    mutationFn: () => api.runBatch(selectedPresetIds),
    onSuccess: (scan) => {
      queryClient.invalidateQueries({ queryKey: ["recent-scans"] });
      router.push(`/results/${scan.id}`);
    }
  });

  const presets = presetsQuery.data ?? [];
  const recentScans = scansQuery.data ?? [];
  const canRunBatch = selectedPresetIds.length > 1;

  const stats = useMemo(() => {
    const running = recentScans.filter((scan) => scan.status === "running" || scan.status === "queued").length;
    const completed = recentScans.filter((scan) => scan.status === "completed").length;
    return { running, completed };
  }, [recentScans]);

  return (
    <>
      <section className="grid-3">
        <div className="card">
          <h3>Session</h3>
          <div className="row">
            <SessionBadge timezoneName={timezoneName} />
            <select value={timezoneName} onChange={(event) => setTimezoneName(event.target.value)}>
              <option value="Australia/Melbourne">Australia/Melbourne</option>
              <option value="America/New_York">US/Eastern</option>
            </select>
          </div>
        </div>
        <div className="card">
          <h3>Scans</h3>
          <p className="mono">running: {stats.running}</p>
          <p className="mono">completed today: {stats.completed}</p>
        </div>
        <div className="card">
          <h3>Auto Refresh</h3>
          <div className="row">
            <select
              value={autoRefreshSeconds}
              onChange={(event) => setAutoRefreshSeconds(Number(event.target.value))}
            >
              <option value={0}>Off</option>
              <option value={15}>15s</option>
              <option value={30}>30s</option>
              <option value={60}>60s</option>
            </select>
            <Link className="btn ghost" href="/presets">
              Open Builder
            </Link>
          </div>
        </div>
      </section>

      <section className="grid-2">
        <div className="card">
          <h2>Presets</h2>
          <p className="muted">Select one preset to scan now, or multiple presets for batch union/intersection.</p>
          <div className="stack">
            {presets.map((preset) => {
              const checked = selectedPresetIds.includes(preset.id);
              return (
                <div key={preset.id} className="card">
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <div className="row">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setSelectedPresetIds((prev) =>
                            checked ? prev.filter((id) => id !== preset.id) : [...prev, preset.id]
                          )
                        }
                        style={{ width: 18, height: 18 }}
                      />
                      <strong>{preset.name}</strong>
                    </div>
                    <button
                      className="btn primary"
                      onClick={() => runScanMutation.mutate(preset.id)}
                      disabled={runScanMutation.isPending}
                    >
                      Scan Now
                    </button>
                  </div>
                  <p className="muted">{preset.description || "No description"}</p>
                </div>
              );
            })}
          </div>
          <div className="row" style={{ marginTop: "0.7rem" }}>
            <button className="btn secondary" onClick={() => runBatchMutation.mutate()} disabled={!canRunBatch}>
              Run Batch ({selectedPresetIds.length})
            </button>
            <span className="muted">Need at least 2 selected</span>
          </div>
        </div>

        <div className="card">
          <h2>Recent Runs</h2>
          <div className="table-shell">
            <table>
              <thead>
                <tr>
                  <th>Scan ID</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th>Rows</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {recentScans.map((scan) => (
                  <tr key={scan.id}>
                    <td className="mono">{scan.id}</td>
                    <td>{scan.kind}</td>
                    <td>{scan.status}</td>
                    <td>{scan.row_count}</td>
                    <td>
                      <Link className="btn ghost" href={`/results/${scan.id}`}>
                        Open
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </>
  );
}

