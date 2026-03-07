from __future__ import annotations

import json
import re
from collections import OrderedDict
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    TradingViewSyncJob,
    TradingViewSyncSource,
    TradingViewWatchlistSyncItem,
    Watchlist,
    WatchlistItem,
)

WATCHLIST_SYMBOL_PATTERN = re.compile(r"\b([A-Z]{1,16}:[A-Z0-9._-]{1,16}|[A-Z][A-Z0-9._-]{0,15})\b")


@dataclass
class WatchlistSyncResult:
    items_total: int
    items_imported: int
    items_updated: int
    items_skipped: int
    items_duplicated: int
    items_failed: int
    details: dict


class TradingViewSyncProvider(Protocol):
    async def sync(self, source: TradingViewSyncSource, session: AsyncSession, user_id: int) -> WatchlistSyncResult:
        ...


class PublicWatchlistTradingViewProvider:
    async def sync(self, source: TradingViewSyncSource, session: AsyncSession, user_id: int) -> WatchlistSyncResult:
        config = source.config_json or {}
        raw_url = str(config.get("url") or "").strip()
        target_watchlist_name = str(config.get("target_watchlist_name") or source.name or "TradingView Imports").strip()
        if not raw_url:
            raise HTTPException(status_code=400, detail="Watchlist source URL is required")

        url = validate_public_watchlist_url(raw_url)
        html = await fetch_watchlist_html(url)
        symbols = parse_symbols_from_watchlist_html(html)
        if not symbols:
            raise HTTPException(status_code=422, detail="Watchlist page returned zero symbols")

        watchlist = await _get_or_create_watchlist(session, user_id=user_id, name=target_watchlist_name)
        existing = await session.execute(select(WatchlistItem).where(WatchlistItem.watchlist_id == watchlist.id))
        existing_items = existing.scalars().all()
        existing_by_key = {_symbol_key(item.exchange, item.ticker): item for item in existing_items}

        imported = 0
        updated = 0
        skipped = 0
        duplicated = 0
        failed = 0

        deduped = dedupe_symbols(symbols)
        job = TradingViewSyncJob(
            source_id=source.id,
            sync_type="watchlist_pull",
            status="running",
            items_total=len(deduped),
        )
        session.add(job)
        await session.flush()

        for raw_symbol in deduped:
            normalized = normalize_symbol(raw_symbol)
            exchange, ticker = split_symbol(normalized)
            status = "imported"
            error = None
            try:
                if exchange is None and ticker in {"NYSE", "NASDAQ", "AMEX"}:
                    duplicated += 1
                    skipped += 1
                    status = "skipped"
                else:
                    key = _symbol_key(exchange, ticker)
                    if key in existing_by_key:
                        duplicated += 1
                        skipped += 1
                        status = "duplicate"
                    else:
                        row = WatchlistItem(
                            watchlist_id=watchlist.id,
                            ticker=ticker,
                            exchange=exchange,
                            tags=["tradingview-sync"],
                        )
                        session.add(row)
                        existing_by_key[key] = row
                        imported += 1
            except Exception as exc:
                failed += 1
                status = "failed"
                error = str(exc)

            session.add(
                TradingViewWatchlistSyncItem(
                    sync_job_id=job.id,
                    raw_value=raw_symbol,
                    normalized_symbol=normalized,
                    status=status,
                    error=error,
                )
            )

        job.status = "completed" if failed == 0 else ("partial" if imported > 0 else "failed")
        job.items_imported = imported
        job.items_updated = updated
        job.items_skipped = skipped
        job.items_duplicated = duplicated
        job.items_failed = failed
        job.details_json = {
            "target_watchlist_id": watchlist.id,
            "target_watchlist_name": watchlist.name,
            "source_url": url,
        }

        await session.commit()

        return WatchlistSyncResult(
            items_total=len(deduped),
            items_imported=imported,
            items_updated=updated,
            items_skipped=skipped,
            items_duplicated=duplicated,
            items_failed=failed,
            details=job.details_json or {},
        )


def validate_public_watchlist_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise HTTPException(status_code=422, detail="Watchlist URL must start with http:// or https://")
    host = (parsed.netloc or "").lower()
    if "tradingview.com" not in host:
        raise HTTPException(status_code=422, detail="Watchlist URL must be a tradingview.com public link")
    return url


async def fetch_watchlist_html(url: str) -> str:
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        response = await client.get(url, headers={"User-Agent": "stock-screener/1.0"})
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Unable to fetch watchlist URL (status {response.status_code})")
    return response.text


def parse_symbols_from_watchlist_html(html: str) -> list[str]:
    symbols: OrderedDict[str, None] = OrderedDict()

    # TradingView often stores symbols as direct exchange:symbol strings in script JSON blobs.
    for match in WATCHLIST_SYMBOL_PATTERN.finditer(html):
        token = normalize_symbol(match.group(1))
        if _looks_like_symbol(token):
            symbols[token] = None

    for fragment in _extract_json_fragments(html):
        try:
            parsed = json.loads(fragment)
        except Exception:
            continue
        for token in _walk_for_symbols(parsed):
            normalized = normalize_symbol(token)
            if _looks_like_symbol(normalized):
                symbols[normalized] = None

    return list(symbols.keys())


def dedupe_symbols(symbols: list[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for symbol in symbols:
        normalized = normalize_symbol(symbol)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        output.append(normalized)
    return output


def normalize_symbol(value: str) -> str:
    cleaned = re.sub(r"\s+", "", value.upper())
    if "/" in cleaned and ":" not in cleaned:
        cleaned = cleaned.replace("/", ":")
    return cleaned.strip(",.;:\"'()[]{}")


def split_symbol(symbol: str) -> tuple[str | None, str]:
    if ":" in symbol:
        exchange, ticker = symbol.split(":", 1)
        return exchange, ticker
    return None, symbol


def _looks_like_symbol(token: str) -> bool:
    if not token:
        return False
    if token in {"HTTPS", "HTTP", "SCRIPT", "CLASS", "TITLE", "PRICE"}:
        return False
    if ":" in token:
        left, right = token.split(":", 1)
        return 1 <= len(left) <= 16 and 1 <= len(right) <= 16 and right.isupper()
    return 1 <= len(token) <= 8 and token.replace(".", "").replace("_", "").replace("-", "").isalnum()


def _walk_for_symbols(value) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"symbol", "ticker", "full_name", "pro_name"} and isinstance(item, str):
                found.append(item)
            found.extend(_walk_for_symbols(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_walk_for_symbols(item))
    return found


def _extract_json_fragments(html: str) -> list[str]:
    fragments: list[str] = []
    for pattern in [r"\"symbols\"\s*:\s*(\[[^\]]+\])"]:
        fragments.extend(re.findall(pattern, html))
    return fragments


async def _get_or_create_watchlist(session: AsyncSession, user_id: int, name: str) -> Watchlist:
    existing = await session.execute(select(Watchlist).where(Watchlist.user_id == user_id, Watchlist.name == name))
    watchlist = existing.scalar_one_or_none()
    if watchlist is not None:
        return watchlist

    watchlist = Watchlist(user_id=user_id, name=name, notes="Auto-synced from TradingView public watchlists")
    session.add(watchlist)
    await session.flush()
    return watchlist


def _symbol_key(exchange: str | None, ticker: str) -> str:
    return f"{exchange or ''}:{ticker}"
