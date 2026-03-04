from __future__ import annotations

import json

from app.config import get_settings
from app.redis_client import get_async_redis, get_sync_redis

settings = get_settings()


def cache_key(params_hash: str) -> str:
    return f"scan:cache:{params_hash}"


async def get_cached_scan(params_hash: str) -> dict | None:
    redis = get_async_redis()
    raw = await redis.get(cache_key(params_hash))
    if not raw:
        return None
    return json.loads(raw)


async def set_cached_scan(params_hash: str, payload: dict) -> None:
    redis = get_async_redis()
    await redis.setex(cache_key(params_hash), settings.scan_cache_seconds, json.dumps(payload))


def set_cached_scan_sync(params_hash: str, payload: dict) -> None:
    redis = get_sync_redis()
    redis.setex(cache_key(params_hash), settings.scan_cache_seconds, json.dumps(payload))


def progress_key(scan_id: int) -> str:
    return f"scan:progress:{scan_id}"


def set_progress_sync(scan_id: int, payload: dict) -> None:
    redis = get_sync_redis()
    redis.set(progress_key(scan_id), json.dumps(payload), ex=60 * 30)


async def get_progress(scan_id: int) -> dict | None:
    redis = get_async_redis()
    raw = await redis.get(progress_key(scan_id))
    if not raw:
        return None
    return json.loads(raw)

