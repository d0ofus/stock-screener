from __future__ import annotations


def add_derived_metrics(row: dict) -> dict:
    close = _num(row.get("close"))
    open_price = _num(row.get("open"))
    high_52 = _num(row.get("high_52_week"))
    low_52 = _num(row.get("low_52_week"))
    volume = _num(row.get("volume"))
    avg_volume = _num(row.get("average_volume_10d_calc"))
    ema20 = _num(row.get("EMA20"))
    sma50 = _num(row.get("SMA50"))
    sma200 = _num(row.get("SMA200"))
    day_high = _num(row.get("High.All"))
    day_low = _num(row.get("Low.All"))

    if close and day_high and day_low and day_high != day_low:
        row["adr_pct"] = ((day_high - day_low) / close) * 100
    if avg_volume and volume:
        row["rvol"] = volume / avg_volume
    if close and open_price:
        row["gap_pct"] = ((open_price - close) / close) * 100
    if close and ema20:
        row["pct_from_ema20"] = ((close - ema20) / ema20) * 100
    if close and sma50:
        row["pct_from_sma50"] = ((close - sma50) / sma50) * 100
    if close and sma200:
        row["pct_from_sma200"] = ((close - sma200) / sma200) * 100
    if close and high_52 and low_52 and high_52 > low_52:
        row["position_52w_pct"] = ((close - low_52) / (high_52 - low_52)) * 100
    return row


def _num(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except (ValueError, TypeError):
        return None

