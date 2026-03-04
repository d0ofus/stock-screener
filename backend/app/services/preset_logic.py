from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from fastapi import HTTPException

from app.schemas import FilterCondition, FilterGroup, PresetBase
from app.services.field_catalog import allowed_operators, load_supported_fields


def canonical_preset_payload(payload: PresetBase | dict) -> dict:
    if isinstance(payload, PresetBase):
        data = payload.model_dump(mode="json")
    else:
        data = payload

    return {
        "universe": data.get("universe", {}),
        "columns": sorted(data.get("columns", [])),
        "filters": _canonical_group(data.get("filters", {})),
        "sorts": sorted(data.get("sorts", []), key=lambda x: (x.get("field", ""), x.get("direction", ""))),
        "post_filters": sorted(data.get("post_filters", []), key=lambda x: (x.get("key", ""), x.get("value", 0))),
    }


def preset_hash(payload: PresetBase | dict, bucket_seconds: int) -> str:
    if isinstance(payload, dict) and ("preset_ids" in payload or "mode" in payload):
        canonical = payload
    else:
        canonical = canonical_preset_payload(payload)
    bucket = int(datetime.now(tz=timezone.utc).timestamp() // bucket_seconds)
    raw = json.dumps({"bucket": bucket, "payload": canonical}, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def validate_preset_fields(payload: PresetBase) -> None:
    fields = set(load_supported_fields())
    for column in payload.columns:
        if column not in fields:
            raise HTTPException(status_code=400, detail=f"Unsupported column: {column}")
    _validate_group(payload.filters, fields)
    for sort in payload.sorts:
        if sort.field not in fields:
            raise HTTPException(status_code=400, detail=f"Unsupported sort field: {sort.field}")


def _validate_group(group: FilterGroup, supported_fields: set[str]) -> None:
    for condition in group.conditions:
        _validate_condition(condition, supported_fields)
    for child in group.groups:
        _validate_group(child, supported_fields)


def _validate_condition(condition: FilterCondition, supported_fields: set[str]) -> None:
    if condition.field not in supported_fields:
        raise HTTPException(status_code=400, detail=f"Unsupported field in filters: {condition.field}")
    if condition.op not in allowed_operators(condition.field):
        raise HTTPException(
            status_code=400,
            detail=f"Operator {condition.op} not valid for {condition.field}",
        )


def evaluate_group(row: dict, group: FilterGroup) -> bool:
    matches: list[bool] = [evaluate_condition(row, condition) for condition in group.conditions]
    matches.extend(evaluate_group(row, child) for child in group.groups)
    if not matches:
        return True
    if group.logic == "ALL":
        return all(matches)
    return any(matches)


def evaluate_condition(row: dict, condition: FilterCondition) -> bool:
    value = row.get(condition.field)
    if value is None:
        return False

    if condition.op == "eq":
        return value == condition.value
    if condition.op == "ne":
        return value != condition.value
    if condition.op == "gt":
        return value > condition.value
    if condition.op == "gte":
        return value >= condition.value
    if condition.op == "lt":
        return value < condition.value
    if condition.op == "lte":
        return value <= condition.value
    if condition.op == "between":
        return condition.value <= value <= condition.value_to
    if condition.op == "in":
        if isinstance(condition.value, list):
            return value in condition.value
        return value == condition.value
    return False


def apply_local_filters(rows: list[dict], filters: FilterGroup) -> list[dict]:
    return [row for row in rows if evaluate_group(row, filters)]


def apply_post_filters(rows: list[dict], post_filters: list[dict]) -> list[dict]:
    filtered = rows
    for post_filter in post_filters:
        key = post_filter["key"]
        value = post_filter["value"]
        if key == "close_within_pct_52w_high":
            filtered = _close_within_pct_52w_high(filtered, value)
        elif key == "rvol_gte":
            filtered = [row for row in filtered if (row.get("relative_volume_10d_calc") or 0) >= value]
        elif key == "adr_pct_gte":
            filtered = [row for row in filtered if (row.get("adr_pct") or 0) >= value]
        elif key == "gap_pct_gte":
            filtered = [row for row in filtered if abs(row.get("gap_pct") or 0) >= value]
    return filtered


def _close_within_pct_52w_high(rows: list[dict], pct: float) -> list[dict]:
    threshold = pct / 100
    out: list[dict] = []
    for row in rows:
        close = row.get("close")
        high_52 = row.get("high_52_week")
        if not close or not high_52:
            continue
        distance = (high_52 - close) / high_52
        if distance <= threshold:
            out.append(row)
    return out


def _canonical_group(group: dict) -> dict:
    return {
        "logic": group.get("logic", "ALL"),
        "conditions": sorted(
            group.get("conditions", []),
            key=lambda x: (x.get("field", ""), x.get("op", ""), str(x.get("value")), str(x.get("value_to"))),
        ),
        "groups": sorted((_canonical_group(child) for child in group.get("groups", [])), key=json.dumps),
    }
