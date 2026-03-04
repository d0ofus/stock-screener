from __future__ import annotations

import polars as pl


def union_and_intersection(
    scan_rows: list[list[dict]], intersection_min_hits: int | None = None
) -> tuple[list[dict], list[dict]]:
    if not scan_rows:
        return [], []

    frames = [pl.DataFrame(rows) for rows in scan_rows if rows]
    if not frames:
        return [], []

    all_rows = pl.concat(frames, how="diagonal_relaxed")
    if "ticker" not in all_rows.columns:
        return [], []

    hits = all_rows.group_by("ticker").len().rename({"len": "scan_hits"})
    union = all_rows.unique(subset=["ticker"], keep="first").join(hits, on="ticker", how="left")

    min_hits = intersection_min_hits or len(frames)
    intersection_tickers = hits.filter(pl.col("scan_hits") >= min_hits).select("ticker")
    intersection = union.join(intersection_tickers, on="ticker", how="inner")
    return union.to_dicts(), intersection.to_dicts()

