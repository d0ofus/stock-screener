import pytest

from app.services import cache_service


class FakeAsyncRedis:
    def __init__(self):
        self.store: dict[str, str] = {}

    async def setex(self, key: str, ttl: int, value: str) -> None:
        self.store[key] = value

    async def get(self, key: str):
        return self.store.get(key)


@pytest.mark.asyncio
async def test_cache_round_trip(monkeypatch):
    fake = FakeAsyncRedis()
    monkeypatch.setattr(cache_service, "get_async_redis", lambda: fake)

    payload = {"rows": [{"ticker": "AAPL"}], "row_count": 1}
    await cache_service.set_cached_scan("abc123", payload)
    cached = await cache_service.get_cached_scan("abc123")
    assert cached == payload


def test_cache_key_namespaced():
    assert cache_service.cache_key("xyz") == "scan:cache:xyz"

