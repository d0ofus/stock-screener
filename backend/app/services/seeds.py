from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Preset


def _sample_presets() -> list[dict]:
    return [
        {
            "name": "High RVOL Breakouts",
            "description": "Relative volume and momentum setup",
            "columns": [
                "ticker",
                "name",
                "exchange",
                "close",
                "volume",
                "relative_volume_10d_calc",
                "change",
                "high_52_week",
            ],
            "filters": {
                "logic": "ALL",
                "conditions": [
                    {"field": "relative_volume_10d_calc", "op": "gte", "value": 2},
                    {"field": "change", "op": "gte", "value": 2},
                ],
                "groups": [],
            },
            "sorts": [{"field": "relative_volume_10d_calc", "direction": "desc"}],
            "post_filters": [{"key": "close_within_pct_52w_high", "value": 5}],
        },
        {
            "name": "52w High Tight",
            "description": "Close near yearly highs with healthy volume",
            "columns": ["ticker", "name", "exchange", "close", "high_52_week", "volume", "average_volume_10d_calc"],
            "filters": {"logic": "ALL", "conditions": [{"field": "volume", "op": "gte", "value": 500000}], "groups": []},
            "sorts": [{"field": "close", "direction": "desc"}],
            "post_filters": [{"key": "close_within_pct_52w_high", "value": 2}],
        },
        {
            "name": "Pullback to 20EMA",
            "description": "Trend pullback candidates",
            "columns": ["ticker", "name", "close", "EMA20", "SMA50", "relative_volume_10d_calc"],
            "filters": {
                "logic": "ALL",
                "conditions": [{"field": "SMA50", "op": "lt", "value": 999999999}],
                "groups": [],
            },
            "sorts": [{"field": "relative_volume_10d_calc", "direction": "desc"}],
            "post_filters": [],
        },
        {
            "name": "Gap & Go watch",
            "description": "Premarket gap momentum watchlist",
            "columns": ["ticker", "name", "exchange", "premarket_change", "volume", "relative_volume_10d_calc"],
            "filters": {
                "logic": "ALL",
                "conditions": [{"field": "premarket_change", "op": "gte", "value": 2}],
                "groups": [],
            },
            "sorts": [{"field": "premarket_change", "direction": "desc"}],
            "post_filters": [{"key": "rvol_gte", "value": 1.5}],
        },
        {
            "name": "Earnings winners (placeholder)",
            "description": "Placeholder until earnings provider is added",
            "columns": ["ticker", "name", "exchange", "change", "volume"],
            "filters": {
                "logic": "ALL",
                "conditions": [{"field": "change", "op": "gte", "value": 4}],
                "groups": [],
            },
            "sorts": [{"field": "change", "direction": "desc"}],
            "post_filters": [],
        },
        {
            "name": "Pocket pivots (approx)",
            "description": "Approximation based on volume and price strength",
            "columns": ["ticker", "name", "close", "volume", "average_volume_10d_calc", "change"],
            "filters": {
                "logic": "ALL",
                "conditions": [
                    {"field": "change", "op": "gte", "value": 1},
                    {"field": "relative_volume_10d_calc", "op": "gte", "value": 1.3},
                ],
                "groups": [],
            },
            "sorts": [{"field": "change", "direction": "desc"}],
            "post_filters": [],
        },
    ]


async def seed_default_presets(session: AsyncSession, user_id: int) -> None:
    presets = _sample_presets()
    for preset in presets:
        row = Preset(
            user_id=user_id,
            name=preset["name"],
            description=preset["description"],
            universe={"market": "america", "include_etfs": False},
            columns=preset["columns"],
            filters=preset["filters"],
            sorts=preset["sorts"],
            post_filters=preset["post_filters"],
        )
        session.add(row)
    await session.flush()

