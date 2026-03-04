from fastapi import APIRouter, Query

from app.config import get_settings
from app.services.field_catalog import allowed_operators, load_supported_fields
from app.services.session_clock import market_session_snapshot

router = APIRouter(prefix="/meta", tags=["meta"])
settings = get_settings()


@router.get("/fields")
async def fields() -> dict:
    fields_list = load_supported_fields()
    return {
        "fields": fields_list,
        "operators": {field: allowed_operators(field) for field in fields_list},
        "default_columns": ["ticker", "name", "exchange", "close", "volume", "relative_volume_10d_calc"],
        "universes": [
            {"id": "america", "label": "US stocks", "include_etfs": False},
            {"id": "america_etf", "label": "US stocks + ETFs", "include_etfs": True},
        ],
    }


@router.get("/session")
async def session_status(timezone_name: str = Query(default=settings.default_timezone)) -> dict:
    return market_session_snapshot(timezone_name)

