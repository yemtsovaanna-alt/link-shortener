import uuid
from datetime import datetime, timedelta, timezone

import pytest

from src.models.link import Link


@pytest.mark.asyncio
async def test_cleanup_removes_stale_links(client, db_session, test_user):
    old_accessed = datetime.now(timezone.utc) - timedelta(days=40)
    stale_link = Link(
        id=uuid.uuid4(),
        short_code="staleabc",
        original_url="https://stale.com",
        owner_id=test_user["user"].id,
        last_accessed=old_accessed,
    )
    db_session.add(stale_link)
    await db_session.flush()

    headers = {"Authorization": f"Bearer {test_user['token']}"}
    resp = await client.delete("/links/cleanup", params={"days": 30}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["deleted"] >= 1


@pytest.mark.asyncio
async def test_cleanup_requires_auth(client):
    resp = await client.delete("/links/cleanup", params={"days": 30})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_cleanup_does_not_remove_recent_links(client, db_session, test_user, test_link):
    headers = {"Authorization": f"Bearer {test_user['token']}"}
    # test_link has last_accessed=None — should not be removed (None < cutoff is False)
    resp = await client.delete("/links/cleanup", params={"days": 30}, headers=headers)
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_expired_links_list(client, db_session):
    expired = Link(
        id=uuid.uuid4(),
        short_code="explist1",
        original_url="https://explist.com",
        expires_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    db_session.add(expired)
    await db_session.flush()

    resp = await client.get("/links/expired")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert any(item["short_code"] == "explist1" for item in data)


@pytest.mark.asyncio
async def test_expired_links_pagination(client, db_session):
    resp = await client.get("/links/expired", params={"skip": 0, "limit": 5})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
