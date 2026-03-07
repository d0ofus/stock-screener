from __future__ import annotations

from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import TradingViewSyncSource, User
from app.services.tradingview_alert_emails import EmailAlertsTradingViewProvider
from app.services.tradingview_watchlists import PublicWatchlistTradingViewProvider


class TradingViewSyncProvider(Protocol):
    async def sync(self, source: TradingViewSyncSource, session: AsyncSession, user_id: int):
        ...


class ExperimentalRemoteTradingViewProvider:
    async def sync(self, source: TradingViewSyncSource, session: AsyncSession, user_id: int):
        raise NotImplementedError("Experimental remote TradingView provider is not implemented")


class TradingViewSyncService:
    def __init__(self) -> None:
        self.watchlist_provider = PublicWatchlistTradingViewProvider()
        self.alert_provider = EmailAlertsTradingViewProvider()

    async def sync_watchlist_source(self, source_id: int, session: AsyncSession, user: User) -> dict:
        result = await session.execute(
            select(TradingViewSyncSource).where(
                TradingViewSyncSource.id == source_id,
                TradingViewSyncSource.source_type == "public_watchlist_url",
                TradingViewSyncSource.is_enabled == True,  # noqa: E712
            )
        )
        source = result.scalar_one_or_none()
        if source is None:
            return {"source_id": source_id, "status": "skipped", "reason": "source_not_found_or_disabled"}

        synced = await self.watchlist_provider.sync(source, session=session, user_id=user.id)
        return {
            "source_id": source.id,
            "source_name": source.name,
            "status": "completed",
            "items_total": synced.items_total,
            "items_imported": synced.items_imported,
            "items_skipped": synced.items_skipped,
            "items_duplicated": synced.items_duplicated,
            "items_failed": synced.items_failed,
            "details": synced.details,
        }

    async def sync_all_watchlist_sources(self, session: AsyncSession, user: User) -> list[dict]:
        result = await session.execute(
            select(TradingViewSyncSource).where(
                TradingViewSyncSource.source_type == "public_watchlist_url",
                TradingViewSyncSource.is_enabled == True,  # noqa: E712
            )
        )
        sources = result.scalars().all()
        outputs: list[dict] = []
        for source in sources:
            outputs.append(await self.sync_watchlist_source(source.id, session=session, user=user))
        return outputs
