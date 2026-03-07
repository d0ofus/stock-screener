from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.config import get_settings
from app.models import TradingViewAlertEvent, TradingViewSyncJob, TradingViewSyncSource, User
from app.schemas import (
    TradingViewAlertEmailConfigIn,
    TradingViewAlertEmailConfigOut,
    TradingViewAlertEventOut,
    TradingViewAlertEventsPage,
    TradingViewIngestEmailRequest,
    TradingViewSyncJobOut,
    TradingViewWatchlistSourceCreate,
    TradingViewWatchlistSourceOut,
    TradingViewWatchlistSourceUpdate,
)
from app.security import get_current_user
from app.services.tradingview_alert_emails import EmailAlertsTradingViewProvider
from app.services.tradingview_sync import TradingViewSyncService
from app.services.tradingview_watchlists import validate_public_watchlist_url

router = APIRouter(prefix="/tradingview", tags=["tradingview"])
service = TradingViewSyncService()
email_provider = EmailAlertsTradingViewProvider()
settings = get_settings()


def ensure_enabled() -> None:
    if not settings.enable_tradingview_sync:
        raise HTTPException(status_code=503, detail="TradingView sync is disabled")


@router.get("/watchlist-sources", response_model=list[TradingViewWatchlistSourceOut])
async def list_watchlist_sources(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> list[TradingViewWatchlistSourceOut]:
    result = await session.execute(
        select(TradingViewSyncSource)
        .where(TradingViewSyncSource.source_type == "public_watchlist_url")
        .order_by(TradingViewSyncSource.updated_at.desc())
    )
    rows = result.scalars().all()
    return [TradingViewWatchlistSourceOut.model_validate(row) for row in rows]


@router.post("/watchlist-sources", response_model=TradingViewWatchlistSourceOut)
async def create_watchlist_source(
    payload: TradingViewWatchlistSourceCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> TradingViewWatchlistSourceOut:
    validate_public_watchlist_url(payload.url)
    source = TradingViewSyncSource(
        source_type="public_watchlist_url",
        name=payload.name,
        is_enabled=payload.is_enabled,
        config_json={"url": payload.url, "target_watchlist_name": payload.target_watchlist_name},
    )
    session.add(source)
    await session.commit()
    await session.refresh(source)
    return TradingViewWatchlistSourceOut.model_validate(source)


@router.patch("/watchlist-sources/{source_id}", response_model=TradingViewWatchlistSourceOut)
async def update_watchlist_source(
    source_id: int,
    payload: TradingViewWatchlistSourceUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> TradingViewWatchlistSourceOut:
    result = await session.execute(
        select(TradingViewSyncSource).where(
            TradingViewSyncSource.id == source_id,
            TradingViewSyncSource.source_type == "public_watchlist_url",
        )
    )
    source = result.scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=404, detail="Watchlist source not found")

    if payload.name is not None:
        source.name = payload.name
    if payload.is_enabled is not None:
        source.is_enabled = payload.is_enabled

    config = dict(source.config_json or {})
    if payload.url is not None:
        validate_public_watchlist_url(payload.url)
        config["url"] = payload.url
    if payload.target_watchlist_name is not None:
        config["target_watchlist_name"] = payload.target_watchlist_name
    source.config_json = config

    await session.commit()
    await session.refresh(source)
    return TradingViewWatchlistSourceOut.model_validate(source)


@router.delete("/watchlist-sources/{source_id}")
async def delete_watchlist_source(
    source_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> dict:
    result = await session.execute(
        select(TradingViewSyncSource).where(
            TradingViewSyncSource.id == source_id,
            TradingViewSyncSource.source_type == "public_watchlist_url",
        )
    )
    source = result.scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=404, detail="Watchlist source not found")
    await session.delete(source)
    await session.commit()
    return {"ok": True}


@router.post("/sync/watchlists")
async def sync_all_watchlists(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> dict:
    results = await service.sync_all_watchlist_sources(session=session, user=user)
    return {"results": results, "count": len(results)}


@router.post("/sync/watchlists/{source_id}")
async def sync_one_watchlist(
    source_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> dict:
    result = await service.sync_watchlist_source(source_id, session=session, user=user)
    return result


@router.get("/alert-email-config", response_model=TradingViewAlertEmailConfigOut)
async def get_alert_email_config(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> TradingViewAlertEmailConfigOut:
    result = await session.execute(
        select(TradingViewSyncSource)
        .where(TradingViewSyncSource.source_type.in_(["alert_email_inbox", "alert_email_webhook"]))
        .order_by(TradingViewSyncSource.updated_at.desc())
        .limit(1)
    )
    source = result.scalar_one_or_none()
    if source is None:
        now = datetime.now(tz=timezone.utc)
        return TradingViewAlertEmailConfigOut(
            id=None,
            source_type="alert_email_webhook",
            name="TradingView Alert Email Webhook",
            is_enabled=False,
            provider_type="webhook",
            sender_allowlist=[],
            subject_contains="TradingView Alert",
            polling_enabled=False,
            created_at=now,
            updated_at=now,
        )

    config = source.config_json or {}
    return TradingViewAlertEmailConfigOut(
        id=source.id,
        source_type=source.source_type,
        name=source.name,
        is_enabled=source.is_enabled,
        provider_type=str(config.get("provider_type") or "webhook"),  # type: ignore[arg-type]
        sender_allowlist=list(config.get("sender_allowlist") or []),
        subject_contains=str(config.get("subject_contains") or ""),
        polling_enabled=bool(config.get("polling_enabled", False)),
        created_at=source.created_at,
        updated_at=source.updated_at,
    )


@router.post("/alert-email-config", response_model=TradingViewAlertEmailConfigOut)
async def upsert_alert_email_config(
    payload: TradingViewAlertEmailConfigIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> TradingViewAlertEmailConfigOut:
    result = await session.execute(
        select(TradingViewSyncSource)
        .where(TradingViewSyncSource.source_type.in_(["alert_email_inbox", "alert_email_webhook"]))
        .order_by(TradingViewSyncSource.updated_at.desc())
        .limit(1)
    )
    source = result.scalar_one_or_none()

    source_type = "alert_email_webhook" if payload.provider_type == "webhook" else "alert_email_inbox"
    config = {
        "provider_type": payload.provider_type,
        "sender_allowlist": payload.sender_allowlist,
        "subject_contains": payload.subject_contains,
        "polling_enabled": payload.polling_enabled,
    }

    if source is None:
        source = TradingViewSyncSource(
            source_type=source_type,
            name=payload.name,
            is_enabled=payload.is_enabled,
            config_json=config,
        )
        session.add(source)
    else:
        source.source_type = source_type
        source.name = payload.name
        source.is_enabled = payload.is_enabled
        source.config_json = config

    await session.commit()
    await session.refresh(source)

    return TradingViewAlertEmailConfigOut(
        id=source.id,
        source_type=source.source_type,
        name=source.name,
        is_enabled=source.is_enabled,
        provider_type=payload.provider_type,
        sender_allowlist=payload.sender_allowlist,
        subject_contains=payload.subject_contains,
        polling_enabled=payload.polling_enabled,
        created_at=source.created_at,
        updated_at=source.updated_at,
    )


@router.post("/ingest/alert-email")
async def ingest_alert_email(
    payload: TradingViewIngestEmailRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> dict:
    result = await session.execute(
        select(TradingViewSyncSource)
        .where(TradingViewSyncSource.source_type.in_(["alert_email_inbox", "alert_email_webhook"]))
        .order_by(TradingViewSyncSource.updated_at.desc())
        .limit(1)
    )
    source = result.scalar_one_or_none()
    if source is not None and not source.is_enabled:
        return {"imported": 0, "duplicated": 0, "skipped": 1, "reason": "alert email ingestion disabled"}

    return await email_provider.ingest_payload(payload.payload, session=session, source=source)


@router.post("/sync/alert-emails")
async def sync_alert_emails(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> dict:
    raise HTTPException(status_code=501, detail="Polling mode is not implemented. Use webhook ingestion route.")


@router.get("/sync-jobs", response_model=list[TradingViewSyncJobOut])
async def list_sync_jobs(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> list[TradingViewSyncJobOut]:
    result = await session.execute(
        select(TradingViewSyncJob).order_by(TradingViewSyncJob.created_at.desc()).offset(offset).limit(limit)
    )
    rows = result.scalars().all()
    return [TradingViewSyncJobOut.model_validate(row) for row in rows]


@router.get("/alert-events", response_model=TradingViewAlertEventsPage)
async def list_alert_events(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    symbol: str | None = Query(default=None),
    search: str | None = Query(default=None),
    source: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    sort_by: str = Query(default="event_time"),
    sort_order: str = Query(default="desc"),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    _enabled: None = Depends(ensure_enabled),
) -> TradingViewAlertEventsPage:
    statement = select(TradingViewAlertEvent)
    filters = []

    if symbol:
        filters.append(TradingViewAlertEvent.symbol == symbol.upper())
    if source:
        filters.append(TradingViewAlertEvent.source == source)
    if date_from:
        filters.append(or_(TradingViewAlertEvent.event_time >= date_from, TradingViewAlertEvent.created_at >= date_from))
    if date_to:
        filters.append(or_(TradingViewAlertEvent.event_time <= date_to, TradingViewAlertEvent.created_at <= date_to))
    if search:
        like = f"%{search}%"
        filters.append(or_(TradingViewAlertEvent.message.ilike(like), TradingViewAlertEvent.subject.ilike(like)))

    if filters:
        statement = statement.where(and_(*filters))

    if sort_by not in {"event_time", "created_at", "received_at"}:
        sort_by = "event_time"
    if sort_order not in {"asc", "desc"}:
        sort_order = "desc"

    primary_column = getattr(TradingViewAlertEvent, sort_by)
    if sort_order == "asc":
        statement = statement.order_by(primary_column.asc(), TradingViewAlertEvent.created_at.asc())
    else:
        statement = statement.order_by(primary_column.desc(), TradingViewAlertEvent.created_at.desc())

    count_result = await session.execute(statement)
    all_rows = count_result.scalars().all()
    total = len(all_rows)
    rows = all_rows[offset : offset + limit]

    return TradingViewAlertEventsPage(
        total=total,
        limit=limit,
        offset=offset,
        rows=[TradingViewAlertEventOut.model_validate(row) for row in rows],
    )
