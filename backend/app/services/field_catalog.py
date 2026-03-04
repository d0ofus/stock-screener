from __future__ import annotations

from functools import lru_cache

NUMERIC_FIELDS = {
    "close",
    "open",
    "volume",
    "average_volume_10d_calc",
    "relative_volume_10d_calc",
    "market_cap_basic",
    "change",
    "change_abs",
    "high_52_week",
    "low_52_week",
    "RSI",
    "EMA20",
    "SMA50",
    "SMA200",
    "Perf.Week",
    "Perf.Month",
    "premarket_change",
    "postmarket_change",
}

STRING_FIELDS = {"ticker", "name", "exchange", "type", "sector", "industry"}

DEFAULT_FIELDS = sorted(NUMERIC_FIELDS | STRING_FIELDS)

OPERATOR_MAP = {
    "string": ["eq", "ne", "in"],
    "number": ["eq", "ne", "gt", "gte", "lt", "lte", "between", "in"],
}


@lru_cache
def load_supported_fields() -> list[str]:
    try:
        from tradingview_screener.constants import COLUMNS

        fields = sorted(set(COLUMNS.values()))
        if fields:
            return fields
    except ImportError:
        pass
    return DEFAULT_FIELDS


def field_type(field: str) -> str:
    if field in NUMERIC_FIELDS:
        return "number"
    return "string"


def allowed_operators(field: str) -> list[str]:
    return OPERATOR_MAP[field_type(field)]

