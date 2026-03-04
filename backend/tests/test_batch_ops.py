from app.services.batch_ops import union_and_intersection


def test_union_and_intersection():
    scan_a = [
        {"ticker": "AAPL", "name": "Apple"},
        {"ticker": "MSFT", "name": "Microsoft"},
        {"ticker": "NVDA", "name": "NVIDIA"},
    ]
    scan_b = [
        {"ticker": "NVDA", "name": "NVIDIA"},
        {"ticker": "META", "name": "Meta"},
        {"ticker": "AAPL", "name": "Apple"},
    ]
    scan_c = [
        {"ticker": "AAPL", "name": "Apple"},
        {"ticker": "TSLA", "name": "Tesla"},
    ]
    union_rows, intersection_rows = union_and_intersection([scan_a, scan_b, scan_c])

    union_tickers = {row["ticker"] for row in union_rows}
    assert union_tickers == {"AAPL", "MSFT", "NVDA", "META", "TSLA"}

    # Default intersection_min_hits equals number of scans, so only symbols in all 3 scans remain.
    intersection_tickers = {row["ticker"] for row in intersection_rows}
    assert intersection_tickers == {"AAPL"}


def test_intersection_with_custom_min_hits():
    scan_a = [{"ticker": "AAPL"}, {"ticker": "MSFT"}]
    scan_b = [{"ticker": "AAPL"}, {"ticker": "NVDA"}]
    scan_c = [{"ticker": "AAPL"}, {"ticker": "MSFT"}]
    _, intersection_rows = union_and_intersection([scan_a, scan_b, scan_c], intersection_min_hits=2)
    intersection_tickers = {row["ticker"] for row in intersection_rows}
    assert intersection_tickers == {"AAPL", "MSFT"}

