"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";

interface SessionBadgeProps {
  timezoneName: string;
}

function formatRemaining(seconds: number | null | undefined): string {
  if (!seconds) return "-";
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  return `${h}h ${m}m`;
}

export function SessionBadge({ timezoneName }: SessionBadgeProps) {
  const sessionQuery = useQuery({
    queryKey: ["session", timezoneName],
    queryFn: () => api.session(timezoneName),
    refetchInterval: 30_000
  });

  const session = String(sessionQuery.data?.session ?? "loading");
  const remaining = Number(sessionQuery.data?.time_remaining_seconds ?? 0);

  const className =
    session === "regular" ? "badge ok" : session === "pre-market" || session === "after-hours" ? "badge warn" : "badge";

  return (
    <div className={className}>
      <span>{session.toUpperCase()}</span>
      <span className="mono">{formatRemaining(remaining)}</span>
    </div>
  );
}

