from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import HTTPException

from app.config import get_settings
from app.schemas import FilterCondition, FilterGroup, PresetBase, SortRule
from app.services.metrics import add_derived_metrics
from app.services.preset_logic import apply_local_filters, apply_post_filters

settings = get_settings()


@dataclass
class ScanPayload:
    rows: list[dict]
    columns: list[str]
    row_count: int
    fetched_at: str


async def run_tradingview_scan(
    preset: PresetBase,
    progress_callback,
) -> ScanPayload:
    columns = _ensure_base_columns(preset.columns)
    server_conditions, full_server_coverage = _extract_server_conditions(preset.filters)

    first_total, first_rows = await _fetch_page(columns, preset.universe, server_conditions, 0)
    rows = first_rows
    max_rows = min(first_total, settings.scan_max_rows)
    page_size = settings.scan_page_size
    await progress_callback(
        {
            "progress": min(0.2, len(rows) / max_rows if max_rows else 0.2),
            "message": f"Fetched {len(rows)} / {max_rows} rows",
            "preview_rows": rows[:100],
        }
    )

    if max_rows > page_size:
        ranges = list(range(page_size, max_rows, page_size))
        semaphore = asyncio.Semaphore(settings.scan_concurrency)
        tasks = [
            _fetch_page_with_gate(semaphore, columns, preset.universe, server_conditions, start)
            for start in ranges
        ]
        for completed, task in enumerate(asyncio.as_completed(tasks), start=1):
            _, page_rows = await task
            rows.extend(page_rows)
            progress = min(0.95, (page_size + completed * page_size) / max_rows)
            await progress_callback(
                {
                    "progress": progress,
                    "message": f"Fetched {len(rows)} / {max_rows} rows",
                    "preview_rows": rows[:500],
                }
            )

    filtered_rows = rows
    if not full_server_coverage:
        filtered_rows = apply_local_filters(filtered_rows, preset.filters)

    filtered_rows = [add_derived_metrics(row) for row in filtered_rows]
    filtered_rows = apply_post_filters(filtered_rows, [post.model_dump() for post in preset.post_filters])
    filtered_rows = _apply_local_sorts(filtered_rows, preset.sorts)
    filtered_rows = _apply_universe_filters(filtered_rows, preset.universe)

    await progress_callback(
        {
            "progress": 1.0,
            "message": f"Completed with {len(filtered_rows)} rows",
            "preview_rows": filtered_rows[:500],
        }
    )
    return ScanPayload(
        rows=filtered_rows,
        columns=columns,
        row_count=len(filtered_rows),
        fetched_at=datetime.now(tz=timezone.utc).isoformat(),
    )


def _apply_universe_filters(rows: list[dict], universe: dict) -> list[dict]:
    include_etfs = bool(universe.get("include_etfs", False))
    if include_etfs:
        return rows
    return [row for row in rows if str(row.get("type", "stock")).lower() != "etf"]


def _ensure_base_columns(columns: list[str]) -> list[str]:
    required = ["ticker", "name", "exchange", "type", "close", "volume", "open", "high_52_week", "low_52_week"]
    final = list(columns)
    for field in required:
        if field not in final:
            final.append(field)
    return final


def _apply_local_sorts(rows: list[dict], sorts: list[SortRule]) -> list[dict]:
    sorted_rows = rows
    for rule in reversed(sorts):
        sorted_rows = sorted(
            sorted_rows,
            key=lambda row: row.get(rule.field, 0),
            reverse=rule.direction == "desc",
        )
    return sorted_rows


async def _fetch_page_with_gate(
    semaphore: asyncio.Semaphore,
    columns: list[str],
    universe: dict,
    server_conditions: list,
    start: int,
) -> tuple[int, list[dict]]:
    async with semaphore:
        return await _fetch_page(columns, universe, server_conditions, start)


async def _fetch_page(
    columns: list[str],
    universe: dict,
    server_conditions: list,
    start: int,
) -> tuple[int, list[dict]]:
    page_size = settings.scan_page_size
    end = start + page_size - 1

    for attempt in range(settings.scan_retry_attempts):
        try:
            return await asyncio.to_thread(
                _fetch_page_sync,
                columns,
                universe,
                server_conditions,
                start,
                end,
            )
        except Exception as exc:  # TradingView client exceptions vary by version.
            if attempt == settings.scan_retry_attempts - 1:
                raise HTTPException(status_code=502, detail=f"TradingView fetch failed: {exc}") from exc
            await asyncio.sleep(settings.scan_retry_wait_seconds * (attempt + 1))
    raise HTTPException(status_code=502, detail="TradingView fetch failed")


def _fetch_page_sync(
    columns: list[str],
    universe: dict,
    server_conditions: list,
    start: int,
    end: int,
) -> tuple[int, list[dict]]:
    query = _build_query(columns=columns, universe=universe, server_conditions=server_conditions, start=start, end=end)
    total_count, df = query.get_scanner_data()
    rows = df.to_dict("records")
    return int(total_count), rows


def _build_query(columns: list[str], universe: dict, server_conditions: list, start: int, end: int):
    try:
        from tradingview_screener import Query
    except ImportError as exc:
        raise HTTPException(status_code=500, detail="tradingview-screener is not installed") from exc

    query = Query().select(*columns).offset(start).limit(end)
    market = universe.get("market", "america")
    if hasattr(query, "set_markets"):
        query = query.set_markets(market)
    if server_conditions:
        query = query.where(*server_conditions)
    return query


def _extract_server_conditions(group: FilterGroup) -> tuple[list, bool]:
    if group.logic != "ALL":
        return [], False
    if group.groups:
        return [], False

    conditions = []
    for condition in group.conditions:
        mapped = _map_server_condition(condition)
        if mapped is None:
            return [], False
        conditions.append(mapped)
    return conditions, True


def _map_server_condition(condition: FilterCondition):
    try:
        from tradingview_screener import col
    except ImportError:
        return None

    left = col(condition.field)
    if condition.op == "eq":
        return left == condition.value
    if condition.op == "ne":
        return left != condition.value
    if condition.op == "gt":
        return left > condition.value
    if condition.op == "gte":
        return left >= condition.value
    if condition.op == "lt":
        return left < condition.value
    if condition.op == "lte":
        return left <= condition.value
    if condition.op == "between":
        if hasattr(left, "between"):
            return left.between(condition.value, condition.value_to)
        return None
    return None
