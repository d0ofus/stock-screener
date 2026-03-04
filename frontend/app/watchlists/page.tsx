"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export default function WatchlistsPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("My shortlist");
  const [notes, setNotes] = useState("");

  const watchlistsQuery = useQuery({
    queryKey: ["watchlists"],
    queryFn: api.listWatchlists
  });

  const createMutation = useMutation({
    mutationFn: () => api.createWatchlist(name, notes),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["watchlists"] })
  });

  return (
    <section className="grid-2">
      <div className="card stack">
        <h2>Watchlists</h2>
        <label>
          Name
          <input value={name} onChange={(event) => setName(event.target.value)} />
        </label>
        <label>
          Notes
          <textarea value={notes} onChange={(event) => setNotes(event.target.value)} />
        </label>
        <button className="btn primary" onClick={() => createMutation.mutate()}>
          Create Watchlist
        </button>
      </div>

      <div className="card stack">
        {(watchlistsQuery.data ?? []).map((watchlist) => (
          <div className="card stack" key={watchlist.id}>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <strong>{watchlist.name}</strong>
              <Link className="btn ghost" href={`/grid?watchlistId=${watchlist.id}`}>
                Open Grid
              </Link>
            </div>
            <span className="muted">{watchlist.notes || "No notes"}</span>
            <div className="row" style={{ flexWrap: "wrap" }}>
              {watchlist.items.slice(0, 20).map((item) => (
                <span key={item.id} className="ticker-chip mono">
                  {item.ticker}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

