import pytest


@pytest.mark.asyncio
async def test_stats_found(client, test_link):
    resp = await client.get(f"/links/{test_link.short_code}/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["short_code"] == test_link.short_code
    assert data["original_url"] == "https://example.com"
    assert "access_count" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_stats_not_found(client):
    resp = await client.get("/links/nonexistent/stats")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_stats_fields(client, test_link):
    resp = await client.get(f"/links/{test_link.short_code}/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert set(data.keys()) >= {"id", "short_code", "original_url", "access_count", "created_at"}


@pytest.mark.asyncio
async def test_stats_cached(client, test_link, mock_redis):
    from unittest.mock import AsyncMock
    import json
    from datetime import datetime, timezone

    cached_stats = {
        "id": str(test_link.id),
        "short_code": test_link.short_code,
        "original_url": "https://example.com",
        "access_count": 42,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "last_accessed": None,
        "expires_at": None,
    }
    mock_redis.get = AsyncMock(return_value=json.dumps(cached_stats))
    resp = await client.get(f"/links/{test_link.short_code}/stats")
    assert resp.status_code == 200
    assert resp.json()["access_count"] == 42
