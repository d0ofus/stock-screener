from __future__ import annotations

import csv
import io
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Preset, ScanRun, User
from app.schemas import ExportRequest, ExportResponse, PresetBase
from app.security import get_current_user
from app.services.batch_ops import union_and_intersection
from app.services.scan_runner import execute_single_scan

router = APIRouter(prefix="/export", tags=["export"])


@router.post("", response_model=ExportResponse)
async def export_rows(
    payload: ExportRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ExportResponse:
    rows = await _resolve_rows(payload, session, user.id)
    if not rows:
        return ExportResponse(filename="empty.csv", row_count=0, csv="", clipboard_text="")

    output = io.StringIO()
    writer = csv.writer(output)

    clipboard_text = ""
    if payload.export_type == "tickers_only":
        writer.writerow(["ticker"])
        for row in rows:
            writer.writerow([row.get("ticker", "")])
        clipboard_text = ",".join(sorted({str(row.get("ticker", "")).upper() for row in rows if row.get("ticker")}))

    elif payload.export_type == "tickers_name_exchange":
        writer.writerow(["ticker", "name", "exchange"])
        for row in rows:
            writer.writerow([row.get("ticker", ""), row.get("name", ""), row.get("exchange", "")])
        clipboard_text = "\n".join(
            f"{row.get('ticker', '')}\t{row.get('name', '')}\t{row.get('exchange', '')}" for row in rows
        )
    else:
        selected_cols = payload.columns or ["ticker", "name", "exchange", "close", "volume"]
        writer.writerow(selected_cols)
        for row in rows:
            writer.writerow([row.get(col, "") for col in selected_cols])
        clipboard_text = "\n".join(",".join(str(row.get(col, "")) for col in selected_cols) for row in rows)

    filename = f"export_{payload.mode}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return ExportResponse(filename=filename, row_count=len(rows), csv=output.getvalue(), clipboard_text=clipboard_text)


async def _resolve_rows(payload: ExportRequest, session: AsyncSession, user_id: int) -> list[dict]:
    if payload.scan_id is not None:
        result = await session.execute(
            select(ScanRun).where(ScanRun.id == payload.scan_id, ScanRun.user_id == user_id)
        )
        run = result.scalar_one_or_none()
        if run is None:
            raise HTTPException(status_code=404, detail="Scan not found")
        data = run.results_json or {}
        if run.kind == "batch":
            return data.get(payload.mode, [])
        return data.get("rows", [])

    if payload.preset_ids:
        rows_per_scan: list[list[dict]] = []
        for preset_id in payload.preset_ids:
            result = await session.execute(
                select(Preset).where(Preset.id == preset_id, Preset.user_id == user_id)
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
            scan_payload = await execute_single_scan(preset_payload)
            rows_per_scan.append(scan_payload.rows)
        union_rows, intersection_rows = union_and_intersection(
            rows_per_scan, intersection_min_hits=payload.intersection_min_hits
        )
        if payload.mode == "intersection":
            return intersection_rows
        return union_rows

    raise HTTPException(status_code=400, detail="Provide scan_id or preset_ids for export")

