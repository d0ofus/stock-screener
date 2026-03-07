from datetime import timezone

from app.services.tradingview_alert_emails import (
    build_alert_event_hash,
    extract_event_time_from_alert_email,
    extract_symbol_from_alert_email,
    parse_tradingview_alert_email,
)


def test_parse_alert_email_extracts_fields():
    payload = {
        "sender": "noreply@tradingview.com",
        "subject": "TradingView Alert: NASDAQ:AAPL",
        "text": "Message: Breakout on AAPL\nTime: 2026-03-07 14:30:00 UTC",
    }
    parsed = parse_tradingview_alert_email(payload)
    assert parsed.symbol == "NASDAQ:AAPL"
    assert parsed.message is not None
    assert parsed.event_time is not None
    assert parsed.event_time.tzinfo == timezone.utc


def test_extract_symbol_fallback_body():
    symbol = extract_symbol_from_alert_email("Alert", "Triggered for NYSE:PLTR right now")
    assert symbol == "NYSE:PLTR"


def test_extract_event_time_from_payload_and_hash_stable():
    payload = {"timestamp": "2026-03-07T12:45:00Z"}
    event_time = extract_event_time_from_alert_email(payload, "none")
    assert event_time is not None

    parsed = parse_tradingview_alert_email(
        {
            "sender": "noreply@tradingview.com",
            "subject": "TradingView Alert: TSLA",
            "text": "Message: TSLA crossed\nTime: 2026-03-07T12:45:00Z",
        }
    )
    h1 = build_alert_event_hash(parsed)
    h2 = build_alert_event_hash(parsed)
    assert h1 == h2
