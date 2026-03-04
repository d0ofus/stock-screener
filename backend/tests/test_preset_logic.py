from app.schemas import FilterGroup, PostFilter, PresetBase, SortRule
from app.services.preset_logic import canonical_preset_payload, preset_hash
from app.services.tradingview_client import _ensure_base_columns


def test_preset_serialization_is_stable_for_hash_inputs():
    preset = PresetBase(
        name="Test",
        universe={"market": "america", "include_etfs": False},
        columns=["volume", "ticker", "close"],
        filters=FilterGroup(
            logic="ALL",
            conditions=[
                {"field": "close", "op": "gt", "value": 10},
                {"field": "volume", "op": "gte", "value": 1000000},
            ],
            groups=[],
        ),
        sorts=[SortRule(field="close", direction="desc")],
        post_filters=[PostFilter(key="rvol_gte", value=2)],
    )
    canonical = canonical_preset_payload(preset)
    assert canonical["columns"] == ["close", "ticker", "volume"]
    assert canonical["filters"]["logic"] == "ALL"
    assert canonical["sorts"][0]["field"] == "close"


def test_preset_hash_is_same_for_equivalent_payload():
    payload_1 = {
        "columns": ["ticker", "close", "volume"],
        "filters": {"logic": "ALL", "conditions": [], "groups": []},
        "sorts": [{"field": "close", "direction": "desc"}],
        "post_filters": [],
        "universe": {"market": "america", "include_etfs": False},
    }
    payload_2 = {
        "columns": ["volume", "ticker", "close"],
        "filters": {"logic": "ALL", "conditions": [], "groups": []},
        "sorts": [{"direction": "desc", "field": "close"}],
        "post_filters": [],
        "universe": {"include_etfs": False, "market": "america"},
    }
    assert preset_hash(payload_1, 60) == preset_hash(payload_2, 60)


def test_scan_columns_include_required_result_shape_fields():
    requested = ["ticker", "close"]
    resolved = _ensure_base_columns(requested)
    for required in ["ticker", "name", "exchange", "type", "close", "volume", "open"]:
        assert required in resolved

