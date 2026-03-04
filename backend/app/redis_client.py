from functools import lru_cache

import redis.asyncio as redis_async
from redis import Redis

from app.config import get_settings


@lru_cache
def get_sync_redis() -> Redis:
    settings = get_settings()
    return Redis.from_url(settings.redis_url, decode_responses=True)


@lru_cache
def get_async_redis() -> redis_async.Redis:
    settings = get_settings()
    return redis_async.from_url(settings.redis_url, decode_responses=True)

