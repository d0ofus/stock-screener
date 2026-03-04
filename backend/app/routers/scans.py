import asyncio
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import Preset, ScanRun, User
from app.schemas import BatchScanRequest, RunScanRequest, ScanResultsPage, ScanRunOut
from app.security import get_current_user, get_user_from_token
from app.services.cache_service import get_cached_scan, get_progress
from app.services.preset_logic import preset_hash
from app.tasks import run_batch_scan, run_single_scan

router = APIRouter(prefix="/scans", tags=["scans"])
settings = get_settings()


@router.get("/recent", response_model=list[ScanRunOut])
async def recent_scans(
    session: AsyncSession = Depends(get_session), user: User = Depends(get_current_user)
) -> list[ScanRunOut]:
    result = await session.execute(
        select(ScanRun).where(ScanRun.user_id == user.id).order_by(ScanRun.started_at.desc()).limit(25)
    )
    runs = result.scalars().all()
    return [ScanRunOut.model_validate(run) for run in runs]


@router.post("/run", response_model=ScanRunOut)
async def run_scan(
    payload: RunScanRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ScanRunOut:
    result = await session.execute(
        select(Preset).where(Preset.id == payload.preset_id, Preset.user_id == user.id)
    )
    preset = result.scalar_one_or_none()
    if preset is None:
        raise HTTPException(status_code=404, detail="Preset not found")

    preset_payload = {
        "universe": preset.universe,
        "columns": preset.columns,
        "filters": preset.filters,
        "sorts": preset.sorts,
        "post_filters": preset.post_filters,
    }
    params = preset_hash(preset_payload, settings.scan_time_bucket_seconds)
    cached = None if payload.force_refresh else await get_cached_scan(params)

    if cached:
        run = ScanRun(
            user_id=user.id,
            preset_id=preset.id,
            kind="single",
            status="completed",
            params_hash=params,
            started_at=datetime.now(tz=timezone.utc),
            finished_at=datetime.now(tz=timezone.utc),
            row_count=len(cached.get("rows", [])),
            progress=1.0,
            results_json=cached,
        )
        session.add(run)
        await session.commit()
        await session.refresh(run)
        return ScanRunOut.model_validate(run)

    run = ScanRun(
        user_id=user.id,
        preset_id=preset.id,
        kind="single",
        status="queued",
        params_hash=params,
        started_at=datetime.now(tz=timezone.utc),
        progress=0.0,
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)
    run_single_scan.send(run.id)
    return ScanRunOut.model_validate(run)


@router.post("/batch", response_model=ScanRunOut)
async def run_batch(
    payload: BatchScanRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ScanRunOut:
    preset_ids = sorted(set(payload.preset_ids))
    result = await session.execute(
        select(Preset.id).where(Preset.id.in_(preset_ids), Preset.user_id == user.id)
    )
    allowed_ids = sorted(row[0] for row in result.all())
    if not allowed_ids:
        raise HTTPException(status_code=404, detail="No presets found")

    params = preset_hash(
        {
            "preset_ids": allowed_ids,
            "mode": "batch",
            "intersection_min_hits": payload.intersection_min_hits,
        },
        settings.scan_time_bucket_seconds,
    )
    cached = None if payload.force_refresh else await get_cached_scan(params)
    if cached:
        run = ScanRun(
            user_id=user.id,
            kind="batch",
            status="completed",
            params_hash=params,
            preset_ids=allowed_ids,
            started_at=datetime.now(tz=timezone.utc),
            finished_at=datetime.now(tz=timezone.utc),
            row_count=len(cached.get("union", [])),
            progress=1.0,
            results_json=cached,
        )
        session.add(run)
        await session.commit()
        await session.refresh(run)
        return ScanRunOut.model_validate(run)

    run = ScanRun(
        user_id=user.id,
        kind="batch",
        status="queued",
        params_hash=params,
        preset_ids=allowed_ids,
        started_at=datetime.now(tz=timezone.utc),
        progress=0.0,
        results_json={"intersection_min_hits": payload.intersection_min_hits},
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)
    run_batch_scan.send(run.id)
    return ScanRunOut.model_validate(run)


@router.get("/{scan_id}", response_model=ScanRunOut)
async def get_scan(scan_id: int, session: AsyncSession = Depends(get_session), user: User = Depends(get_current_user)):
    result = await session.execute(select(ScanRun).where(ScanRun.id == scan_id, ScanRun.user_id == user.id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Scan not found")
    return ScanRunOut.model_validate(run)


@router.get("/{scan_id}/results", response_model=ScanResultsPage)
async def scan_results(
    scan_id: int,
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=250, ge=1, le=2000),
    dataset: str = Query(default="rows"),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ScanResultsPage:
    result = await session.execute(select(ScanRun).where(ScanRun.id == scan_id, ScanRun.user_id == user.id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Scan not found")

    payload = run.results_json or {}
    if run.kind == "batch":
        if dataset not in {"union", "intersection"}:
            dataset = "union"
    else:
        dataset = "rows"

    rows = payload.get(dataset, [])
    if run.status in {"queued", "running"} and not rows:
        progress = await get_progress(scan_id)
        if progress and isinstance(progress.get("preview_rows"), list):
            rows = progress["preview_rows"]
    total = len(rows)
    next_cursor = cursor + limit if cursor + limit < total else None
    return ScanResultsPage(
        scan_id=scan_id,
        status=run.status,
        dataset=dataset,
        rows=rows[cursor : cursor + limit],
        next_cursor=next_cursor,
        total=total,
    )


@router.get("/{scan_id}/events")
async def scan_events(
    scan_id: int,
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
):
    auth_token = token
    if auth_token is None and authorization and authorization.startswith("Bearer "):
        auth_token = authorization.replace("Bearer ", "", 1)
    if auth_token is None:
        raise HTTPException(status_code=401, detail="Missing token")

    user = await get_user_from_token(session, auth_token)
    result = await session.execute(select(ScanRun).where(ScanRun.id == scan_id, ScanRun.user_id == user.id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Scan not found")

    async def event_stream():
        while True:
            progress = await get_progress(scan_id)
            if progress:
                yield f"data: {json.dumps(progress)}\n\n"
                if progress.get("status") in {"completed", "failed"}:
                    break
            else:
                refresh = await session.execute(
                    select(ScanRun.status, ScanRun.progress, ScanRun.row_count, ScanRun.error_message).where(
                        ScanRun.id == scan_id
                    )
                )
                status_row = refresh.first()
                if status_row:
                    payload = {
                        "scan_id": scan_id,
                        "status": status_row[0],
                        "progress": status_row[1],
                        "row_count": status_row[2],
                        "message": status_row[3],
                    }
                    yield f"data: {json.dumps(payload)}\n\n"
                    if status_row[0] in {"completed", "failed"}:
                        break
            await asyncio.sleep(1)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
