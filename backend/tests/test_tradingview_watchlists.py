from app.services.tradingview_watchlists import (
    dedupe_symbols,
    normalize_symbol,
    parse_symbols_from_watchlist_html,
    split_symbol,
    validate_public_watchlist_url,
)


def test_validate_public_watchlist_url_accepts_tradingview():
    assert validate_public_watchlist_url("https://www.tradingview.com/watchlists/abc123/")


def test_validate_public_watchlist_url_rejects_non_tradingview():
    try:
        validate_public_watchlist_url("https://example.com/watchlists/abc")
        assert False
    except Exception as exc:
        assert "tradingview.com" in str(exc)


def test_parse_symbols_from_watchlist_html_extracts_and_dedupes():
    html = """
    <html>
      <script>
        var data = {"symbols": ["NASDAQ:AAPL", "NYSE:PLTR", "NASDAQ:AAPL"]};
      </script>
      <div>Symbol: AMEX:SPY</div>
    </html>
    """
    symbols = parse_symbols_from_watchlist_html(html)
    assert "NASDAQ:AAPL" in symbols
    assert "NYSE:PLTR" in symbols
    assert "AMEX:SPY" in symbols


def test_symbol_normalization_and_split():
    assert normalize_symbol(" nasdaq:aapl ") == "NASDAQ:AAPL"
    assert split_symbol("NASDAQ:AAPL") == ("NASDAQ", "AAPL")
    assert split_symbol("AAPL") == (None, "AAPL")


def test_dedupe_symbols():
    deduped = dedupe_symbols(["NASDAQ:AAPL", "nasdaq:aapl", "AAPL"])
    assert deduped == ["NASDAQ:AAPL", "AAPL"]
