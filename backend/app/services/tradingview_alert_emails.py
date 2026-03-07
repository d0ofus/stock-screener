from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from dateutil import parser as date_parser
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import TradingViewAlertEvent, TradingViewSyncJob, TradingViewSyncSource


@dataclass
class ParsedAlertEmail:
    symbol: str | None
    message: str | None
    event_time: datetime | None
    sender: str | None
    subject: str | None
    payload_raw: str | None
    content_type: str | None


class EmailAlertsTradingViewProvider:
    async def ingest_payload(self, payload: dict, session: AsyncSession, source: TradingViewSyncSource | None) -> dict:
        parsed = parse_tradingview_alert_email(payload)
        if source is not None and not _matches_filters(parsed, source.config_json or {}):
            return {"imported": 0, "duplicated": 0, "skipped": 1}

        event_hash = build_alert_event_hash(parsed)
        duplicate = await dedupe_alert_event(session, event_hash)

        job = TradingViewSyncJob(
            source_id=source.id if source else None,
            sync_type="alert_email_webhook",
            status="running",
            items_total=1,
        )
        session.add(job)
        await session.flush()

        if duplicate:
            job.status = "completed"
            job.items_duplicated = 1
            job.items_skipped = 1
            await session.commit()
            return {"imported": 0, "duplicated": 1, "skipped": 1, "event_hash": event_hash}

        event = TradingViewAlertEvent(
            source="tradingview_email",
            source_id=source.id if source else None,
            event_hash=event_hash,
            symbol=parsed.symbol,
            message=parsed.message,
            event_time=parsed.event_time,
            sender=parsed.sender,
            subject=parsed.subject,
            payload_raw=parsed.payload_raw,
            content_type=parsed.content_type,
            sync_job_id=job.id,
            received_at=datetime.now(tz=timezone.utc),
        )
        session.add(event)

        job.status = "completed"
        job.items_imported = 1
        job.details_json = {"symbol": parsed.symbol, "event_time": parsed.event_time.isoformat() if parsed.event_time else None}
        await session.commit()

        return {"imported": 1, "duplicated": 0, "skipped": 0, "event_hash": event_hash}


def parse_tradingview_alert_email(payload: dict) -> ParsedAlertEmail:
    sender = _first_str(payload, ["sender", "from", "from_email"])
    subject = _first_str(payload, ["subject"])
    text = _first_str(payload, ["text", "text_body", "stripped-text"])
    html = _first_str(payload, ["html", "html_body", "stripped-html"])
    body = text or _strip_html(html or "")
    if not body and not subject:
        raise HTTPException(status_code=422, detail="Alert email payload is empty")

    symbol = extract_symbol_from_alert_email(subject or "", body or "")
    event_time = extract_event_time_from_alert_email(payload, body or "")
    message = _extract_message(body or "")
    raw_content = json.dumps(payload, default=str)
    return ParsedAlertEmail(
        symbol=symbol,
        message=message,
        event_time=event_time,
        sender=sender,
        subject=subject,
        payload_raw=raw_content,
        content_type="text/plain" if text else ("text/html" if html else None),
    )


def extract_symbol_from_alert_email(subject: str, body: str) -> str | None:
    source_text = f"{subject}\n{body}".upper()

    exchange_match = re.search(r"\b([A-Z]{1,16}:[A-Z0-9._-]{1,16})\b", source_text)
    if exchange_match:
        return exchange_match.group(1)

    skip_tokens = {"ALERT", "MESSAGE", "TRADINGVIEW", "TIME", "DATE", "NOW", "FOR", "TRIGGERED"}
    for match in re.finditer(r"\b([A-Z]{1,6})\b", source_text):
        token = match.group(1)
        if token in skip_tokens:
            continue
        return token
    return None


def extract_event_time_from_alert_email(payload: dict, body: str) -> datetime | None:
    candidates = [
        _first_str(payload, ["date", "timestamp", "event_time"]),
        _regex_capture(body, r"(?:time|date)\s*[:\-]\s*([^\n]+)"),
    ]
    for candidate in candidates:
        if not candidate:
            continue
        try:
            parsed = date_parser.parse(candidate)
        except Exception:
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    return None


def build_alert_event_hash(parsed: ParsedAlertEmail) -> str:
    payload = "|".join(
        [
            parsed.symbol or "",
            parsed.message or "",
            parsed.event_time.isoformat() if parsed.event_time else "",
            parsed.sender or "",
            parsed.subject or "",
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def dedupe_alert_event(session: AsyncSession, event_hash: str) -> bool:
    result = await session.execute(select(TradingViewAlertEvent.id).where(TradingViewAlertEvent.event_hash == event_hash))
    return result.first() is not None


def _matches_filters(parsed: ParsedAlertEmail, config: dict) -> bool:
    sender_filter = [item.strip().lower() for item in (config.get("sender_allowlist") or []) if str(item).strip()]
    subject_contains = str(config.get("subject_contains") or "").strip().lower()

    sender_value = (parsed.sender or "").lower()
    subject_value = (parsed.subject or "").lower()

    if sender_filter and not any(token in sender_value for token in sender_filter):
        return False
    if subject_contains and subject_contains not in subject_value:
        return False
    return True


def _extract_message(body: str) -> str | None:
    if not body:
        return None
    line = next((item.strip() for item in body.splitlines() if item.strip()), "")
    return line[:2000] if line else None


def _first_str(payload: dict, keys: list[str]) -> str | None:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _strip_html(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html).strip()


def _regex_capture(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return None
    value = match.group(1).strip()
    return value if value else None
