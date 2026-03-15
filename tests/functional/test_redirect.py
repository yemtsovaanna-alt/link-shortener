import uuid
from datetime import datetime, timedelta, timezone

import pytest

from src.models.link import Link


@pytest.mark.asyncio
async def test_redirect_found(client, test_link):
    resp = await client.get(f"/links/{test_link.short_code}", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == "https://example.com"


@pytest.mark.asyncio
async def test_redirect_not_found(client):
    resp = await client.get("/links/nonexistent", follow_redirects=False)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_redirect_expired(client, db_session):
    expired_link = Link(
        id=uuid.uuid4(),
        short_code="expiredx",
        original_url="https://expired.com",
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    db_session.add(expired_link)
    await db_session.flush()

    resp = await client.get("/links/expiredx", follow_redirects=False)
    assert resp.status_code == 410


@pytest.mark.asyncio
async def test_redirect_cache_hit(client, test_link, mock_redis):
    from unittest.mock import AsyncMock
    import json

    # Simulate cache hit
    mock_redis.get = AsyncMock(return_value=json.dumps("https://cached.com"))
    resp = await client.get(f"/links/{test_link.short_code}", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == "https://cached.com"


@pytest.mark.asyncio
async def test_redirect_cache_miss_populates_cache(client, test_link, mock_redis):
    from unittest.mock import AsyncMock

    mock_redis.get = AsyncMock(return_value=None)
    resp = await client.get(f"/links/{test_link.short_code}", follow_redirects=False)
    assert resp.status_code == 302
    mock_redis.setex.assert_called()
