from __future__ import annotations

from datetime import datetime, timezone

from app.schemas import PresetBase
from app.services.cache_service import set_progress_sync
from app.services.tradingview_client import ScanPayload, run_tradingview_scan


async def execute_single_scan(preset: PresetBase, scan_id: int | None = None) -> ScanPayload:
    async def progress_callback(payload: dict) -> None:
        if scan_id is not None:
            set_progress_sync(
                scan_id,
                {
                    "scan_id": scan_id,
                    "progress": payload.get("progress", 0.0),
                    "status": "running",
                    "message": payload.get("message", ""),
                    "preview_rows": payload.get("preview_rows", []),
                    "updated_at": datetime.now(tz=timezone.utc).isoformat(),
                },
            )

    return await run_tradingview_scan(preset, progress_callback)
