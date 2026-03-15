import pytest


@pytest.mark.asyncio
async def test_search_found(client, test_link):
    resp = await client.get("/links/search", params={"original_url": "https://example.com"})
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert any(item["short_code"] == test_link.short_code for item in data)


@pytest.mark.asyncio
async def test_search_not_found(client):
    resp = await client.get("/links/search", params={"original_url": "https://nonexistent-url.com"})
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_search_requires_url_param(client):
    resp = await client.get("/links/search")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_search_cached(client, test_link, mock_redis):
    from unittest.mock import AsyncMock
    import json

    cached = [
        {
            "id": str(test_link.id),
            "short_code": test_link.short_code,
            "original_url": "https://example.com",
            "owner_id": None,
            "created_at": "2026-01-01T00:00:00+00:00",
            "expires_at": None,
            "access_count": 0,
        }
    ]
    mock_redis.get = AsyncMock(return_value=json.dumps(cached))
    resp = await client.get("/links/search", params={"original_url": "https://example.com"})
    assert resp.status_code == 200
    assert len(resp.json()) == 1
