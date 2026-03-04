from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import dramatiq
from dramatiq.brokers.redis import RedisBroker
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Preset, ScanRun
from app.schemas import PresetBase
from app.services.batch_ops import union_and_intersection
from app.services.cache_service import set_cached_scan_sync, set_progress_sync
from app.services.scan_runner import execute_single_scan

settings = get_settings()
broker = RedisBroker(url=settings.redis_url)
dramatiq.set_broker(broker)


@dramatiq.actor(max_retries=0, queue_name="scan")
def run_single_scan(scan_run_id: int) -> None:
    asyncio.run(_process_scan(scan_run_id))


@dramatiq.actor(max_retries=0, queue_name="scan")
def run_batch_scan(scan_run_id: int) -> None:
    asyncio.run(_process_scan(scan_run_id))


async def _process_scan(scan_run_id: int) -> None:
    async with SessionLocal() as session:
        result = await session.execute(select(ScanRun).where(ScanRun.id == scan_run_id))
        scan = result.scalar_one_or_none()
        if scan is None:
            return

        scan.status = "running"
        scan.progress = 0.01
        scan.started_at = datetime.now(tz=timezone.utc)
        await session.commit()

        try:
            if scan.kind == "single":
                payload = await _run_single(session, scan)
            else:
                payload = await _run_batch(session, scan)

            scan.results_json = payload
            scan.row_count = len(payload["rows"]) if scan.kind == "single" else len(payload["union"])
            scan.status = "completed"
            scan.progress = 1.0
            scan.finished_at = datetime.now(tz=timezone.utc)
            await session.commit()

            set_cached_scan_sync(scan.params_hash, payload)
            set_progress_sync(
                scan.id,
                {
                    "scan_id": scan.id,
                    "status": "completed",
                    "progress": 1.0,
                    "message": "Scan completed",
                    "row_count": scan.row_count,
                    "updated_at": datetime.now(tz=timezone.utc).isoformat(),
                },
            )
        except Exception as exc:
            scan.status = "failed"
            scan.error_message = str(exc)
            scan.finished_at = datetime.now(tz=timezone.utc)
            scan.progress = 1.0
            await session.commit()
            set_progress_sync(
                scan.id,
                {
                    "scan_id": scan.id,
                    "status": "failed",
                    "progress": 1.0,
                    "message": str(exc),
                    "updated_at": datetime.now(tz=timezone.utc).isoformat(),
                },
            )
            raise


async def _run_single(session, scan: ScanRun) -> dict:
    result = await session.execute(
        select(Preset).where(Preset.id == scan.preset_id, Preset.user_id == scan.user_id)
    )
    preset = result.scalar_one_or_none()
    if preset is None:
        raise RuntimeError("Preset not found")

    preset_payload = PresetBase(
        name=preset.name,
        description=preset.description,
        universe=preset.universe,
        columns=preset.columns,
        filters=preset.filters,
        sorts=preset.sorts,
        post_filters=preset.post_filters,
    )
    scan_result = await execute_single_scan(preset_payload, scan.id)
    return {
        "rows": scan_result.rows,
        "columns": scan_result.columns,
        "row_count": scan_result.row_count,
        "fetched_at": scan_result.fetched_at,
    }


async def _run_batch(session, scan: ScanRun) -> dict:
    preset_ids = scan.preset_ids or []
    if not preset_ids:
        raise RuntimeError("No preset IDs supplied for batch run")

    rows_by_preset: list[list[dict]] = []
    breakdown: list[dict] = []
    for index, preset_id in enumerate(preset_ids, start=1):
        result = await session.execute(
            select(Preset).where(Preset.id == preset_id, Preset.user_id == scan.user_id)
        )
        preset = result.scalar_one_or_none()
        if preset is None:
            continue

        preset_payload = PresetBase(
            name=preset.name,
            description=preset.description,
            universe=preset.universe,
            columns=preset.columns,
            filters=preset.filters,
            sorts=preset.sorts,
            post_filters=preset.post_filters,
        )

        progress_base = (index - 1) / len(preset_ids)
        set_progress_sync(
            scan.id,
            {
                "scan_id": scan.id,
                "status": "running",
                "progress": progress_base,
                "message": f"Running preset {index}/{len(preset_ids)}: {preset.name}",
                "updated_at": datetime.now(tz=timezone.utc).isoformat(),
            },
        )
        scan_result = await execute_single_scan(preset_payload, scan.id)
        rows_by_preset.append(scan_result.rows)
        breakdown.append({"preset_id": preset.id, "name": preset.name, "row_count": scan_result.row_count})

    intersection_min_hits = (scan.results_json or {}).get("intersection_min_hits")
    union_rows, intersection_rows = union_and_intersection(
        rows_by_preset, intersection_min_hits=intersection_min_hits
    )
    return {
        "union": union_rows,
        "intersection": intersection_rows,
        "scan_breakdown": breakdown,
        "preset_ids": preset_ids,
        "rows": union_rows,
    }

