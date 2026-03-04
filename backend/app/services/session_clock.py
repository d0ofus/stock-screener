from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas_market_calendars as mcal

US_TZ = ZoneInfo("America/New_York")


def market_session_snapshot(display_tz: str) -> dict:
    now_utc = datetime.now(tz=ZoneInfo("UTC"))
    now_us = now_utc.astimezone(US_TZ)
    now_display = now_utc.astimezone(ZoneInfo(display_tz))
    calendar = mcal.get_calendar("NYSE")

    start = (now_us - timedelta(days=2)).date()
    end = (now_us + timedelta(days=10)).date()
    schedule = calendar.schedule(start_date=start, end_date=end)
    today_schedule = schedule.loc[schedule.index == now_us.date()]

    if today_schedule.empty:
        next_open = _next_open(schedule, now_us)
        return {
            "display_timezone": display_tz,
            "display_time": now_display.isoformat(),
            "us_time": now_us.isoformat(),
            "session": "closed",
            "time_remaining_seconds": None,
            "next_open": next_open,
            "is_holiday": True,
        }

    open_time = today_schedule.iloc[0]["market_open"].tz_convert(US_TZ).to_pydatetime()
    close_time = today_schedule.iloc[0]["market_close"].tz_convert(US_TZ).to_pydatetime()
    pre_start = open_time - timedelta(hours=5, minutes=30)
    post_end = close_time + timedelta(hours=4)

    if pre_start <= now_us < open_time:
        session = "pre-market"
        remaining = int((open_time - now_us).total_seconds())
    elif open_time <= now_us < close_time:
        session = "regular"
        remaining = int((close_time - now_us).total_seconds())
    elif close_time <= now_us < post_end:
        session = "after-hours"
        remaining = int((post_end - now_us).total_seconds())
    else:
        session = "closed"
        remaining = None

    next_open = _next_open(schedule, now_us)
    return {
        "display_timezone": display_tz,
        "display_time": now_display.isoformat(),
        "us_time": now_us.isoformat(),
        "session": session,
        "time_remaining_seconds": remaining,
        "next_open": next_open,
        "is_holiday": False,
    }


def _next_open(schedule, now_us: datetime) -> str | None:
    future = schedule[schedule["market_open"].dt.tz_convert(US_TZ) > now_us]
    if future.empty:
        return None
    return future.iloc[0]["market_open"].tz_convert(US_TZ).to_pydatetime().isoformat()

