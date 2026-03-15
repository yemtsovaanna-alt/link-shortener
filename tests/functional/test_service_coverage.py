"""Extra tests to push coverage above 90%."""
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from src.auth.service import authenticate_user, register_user
from src.auth.schemas import UserCreate
from src.auth.utils import decode_jwt, create_jwt
from src.database.redis_client import cache_delete, cache_get, cache_set
from src.links.service import (
    cleanup_links,
    create_link,
    delete_link,
    get_expired_links,
    get_link_by_short_code,
    get_stats,
    increment_stats,
    redirect_link,
    search_links,
    update_link,
)
from src.links.schemas import LinkCreate, LinkUpdate
from src.models.link import Link
from src.models.user import User


# --- auth/service.py ---

@pytest.mark.asyncio
async def test_register_user_service(db_session):
    data = UserCreate(username="svcuser", email="svc@example.com", password="pass")
    user = await register_user(db_session, data)
    assert user.username == "svcuser"
    assert user.id is not None


@pytest.mark.asyncio
async def test_register_user_duplicate_raises(db_session):
    data = UserCreate(username="dupuser", email="dup@example.com", password="pass")
    await register_user(db_session, data)
    with pytest.raises(ValueError, match="already registered"):
        await register_user(db_session, data)


@pytest.mark.asyncio
async def test_authenticate_user_success(db_session):
    from src.auth.utils import hash_password
    user = User(
        id=uuid.uuid4(),
        username="authsvc",
        email="authsvc@example.com",
        hashed_password=hash_password("mypass"),
    )
    db_session.add(user)
    await db_session.flush()
    result = await authenticate_user(db_session, "authsvc", "mypass")
    assert result is not None
    assert result.username == "authsvc"


@pytest.mark.asyncio
async def test_authenticate_user_wrong_password(db_session):
    from src.auth.utils import hash_password
    user = User(
        id=uuid.uuid4(),
        username="authsvc2",
        email="authsvc2@example.com",
        hashed_password=hash_password("correct"),
    )
    db_session.add(user)
    await db_session.flush()
    result = await authenticate_user(db_session, "authsvc2", "wrong")
    assert result is None


@pytest.mark.asyncio
async def test_authenticate_user_not_found(db_session):
    result = await authenticate_user(db_session, "nonexistentuser", "pass")
    assert result is None


# --- auth/utils.py ---

def test_decode_jwt_invalid():
    result = decode_jwt("not.a.valid.token")
    assert result is None


# --- database/redis_client.py ---

@pytest.mark.asyncio
async def test_cache_get_none():
    redis = MagicMock()
    redis.get = AsyncMock(return_value=None)
    result = await cache_get(redis, "missing_key")
    assert result is None


@pytest.mark.asyncio
async def test_cache_get_json():
    import json
    redis = MagicMock()
    redis.get = AsyncMock(return_value=json.dumps({"key": "val"}))
    result = await cache_get(redis, "some_key")
    assert result == {"key": "val"}


@pytest.mark.asyncio
async def test_cache_get_string():
    redis = MagicMock()
    redis.get = AsyncMock(return_value="plain_string")
    result = await cache_get(redis, "str_key")
    assert result == "plain_string"


@pytest.mark.asyncio
async def test_cache_set_dict():
    redis = MagicMock()
    redis.setex = AsyncMock()
    await cache_set(redis, "key", {"a": 1}, 60)
    redis.setex.assert_called_once()


@pytest.mark.asyncio
async def test_cache_set_string():
    redis = MagicMock()
    redis.setex = AsyncMock()
    await cache_set(redis, "key", "value", 60)
    redis.setex.assert_called_once_with("key", 60, "value")


@pytest.mark.asyncio
async def test_cache_delete_multiple():
    redis = MagicMock()
    redis.delete = AsyncMock(return_value=2)
    await cache_delete(redis, "k1", "k2")
    redis.delete.assert_called_once_with("k1", "k2")


@pytest.mark.asyncio
async def test_cache_delete_no_keys():
    redis = MagicMock()
    redis.delete = AsyncMock()
    await cache_delete(redis)
    redis.delete.assert_not_called()


# --- links/service.py ---

@pytest.fixture
def mock_redis():
    redis = MagicMock()
    redis.get = AsyncMock(return_value=None)
    redis.setex = AsyncMock(return_value=True)
    redis.delete = AsyncMock(return_value=1)
    return redis


@pytest.mark.asyncio
async def test_get_link_by_short_code_missing(db_session, mock_redis):
    result = await get_link_by_short_code(db_session, "missing123")
    assert result is None


@pytest.mark.asyncio
async def test_redirect_link_not_found(db_session, mock_redis):
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await redirect_link(db_session, mock_redis, "nothere")
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_redirect_link_expired(db_session, mock_redis):
    from datetime import timedelta
    from fastapi import HTTPException
    link = Link(
        id=uuid.uuid4(),
        short_code="expiredz",
        original_url="https://expired.com",
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    db_session.add(link)
    await db_session.flush()
    with pytest.raises(HTTPException) as exc:
        await redirect_link(db_session, mock_redis, "expiredz")
    assert exc.value.status_code == 410


@pytest.mark.asyncio
async def test_redirect_link_cache_hit(db_session, mock_redis):
    import json
    mock_redis.get = AsyncMock(return_value=json.dumps("https://cached.com"))
    url = await redirect_link(db_session, mock_redis, "anything")
    assert url == "https://cached.com"


@pytest.mark.asyncio
async def test_increment_stats_missing_link(db_session, mock_redis):
    # Should not raise even if link is missing
    await increment_stats(db_session, mock_redis, "nothere")


@pytest.mark.asyncio
async def test_increment_stats_existing_link(db_session, mock_redis):
    link = Link(
        id=uuid.uuid4(),
        short_code="statlink",
        original_url="https://stat.com",
        access_count=0,
    )
    db_session.add(link)
    await db_session.flush()
    await increment_stats(db_session, mock_redis, "statlink")
    await db_session.refresh(link)
    assert link.access_count == 1
    assert link.last_accessed is not None


@pytest.mark.asyncio
async def test_get_stats_not_found(db_session, mock_redis):
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await get_stats(db_session, mock_redis, "nolink")
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_get_stats_cache_hit(db_session, mock_redis):
    import json
    stats_data = {
        "id": str(uuid.uuid4()),
        "short_code": "cached1",
        "original_url": "https://example.com",
        "access_count": 5,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "last_accessed": None,
        "expires_at": None,
    }
    mock_redis.get = AsyncMock(return_value=json.dumps(stats_data))
    result = await get_stats(db_session, mock_redis, "cached1")
    assert result.access_count == 5


@pytest.mark.asyncio
async def test_create_link_collision_fallback(db_session, mock_redis):
    from unittest.mock import patch
    owner = User(
        id=uuid.uuid4(),
        username="colowner",
        email="col@example.com",
        hashed_password="x",
    )
    db_session.add(owner)

    existing = Link(id=uuid.uuid4(), short_code="aaaaaaaa", original_url="https://x.com")
    db_session.add(existing)
    await db_session.flush()

    call_count = 0
    original_generate = __import__("src.links.utils", fromlist=["generate_short_code"]).generate_short_code

    def generate_with_first_collision(length=8):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return "aaaaaaaa"  # collision on first try
        return original_generate(length)

    with patch("src.links.service.generate_short_code", side_effect=generate_with_first_collision):
        data = LinkCreate(original_url="https://collision.com")
        link = await create_link(db_session, mock_redis, data, owner)
    assert link.short_code != "aaaaaaaa"


@pytest.mark.asyncio
async def test_update_link_not_found_service(db_session, mock_redis):
    from fastapi import HTTPException
    owner = User(id=uuid.uuid4(), username="upd1", email="upd1@x.com", hashed_password="x")
    db_session.add(owner)
    await db_session.flush()
    with pytest.raises(HTTPException) as exc:
        await update_link(db_session, mock_redis, "nocode", LinkUpdate(original_url="https://x.com"), owner)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_update_link_forbidden(db_session, mock_redis):
    from fastapi import HTTPException
    owner = User(id=uuid.uuid4(), username="upd2", email="upd2@x.com", hashed_password="x")
    other = User(id=uuid.uuid4(), username="upd3", email="upd3@x.com", hashed_password="x")
    db_session.add(owner)
    db_session.add(other)
    link = Link(id=uuid.uuid4(), short_code="forbupd", original_url="https://x.com", owner_id=owner.id)
    db_session.add(link)
    await db_session.flush()
    with pytest.raises(HTTPException) as exc:
        await update_link(db_session, mock_redis, "forbupd", LinkUpdate(original_url="https://y.com"), other)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_update_link_clears_expires_at(db_session, mock_redis):
    from datetime import timedelta
    owner = User(id=uuid.uuid4(), username="upd4", email="upd4@x.com", hashed_password="x")
    db_session.add(owner)
    future = datetime.now(timezone.utc) + timedelta(days=1)
    link = Link(
        id=uuid.uuid4(),
        short_code="updexp",
        original_url="https://x.com",
        owner_id=owner.id,
        expires_at=future,
    )
    db_session.add(link)
    await db_session.flush()
    updated = await update_link(
        db_session, mock_redis, "updexp",
        LinkUpdate(original_url="https://new.com", expires_at=future),
        owner,
    )
    # SQLite strips timezone info; compare naive timestamps
    assert updated.expires_at.replace(tzinfo=None) == future.replace(tzinfo=None)


@pytest.mark.asyncio
async def test_delete_link_not_found_service(db_session, mock_redis):
    from fastapi import HTTPException
    owner = User(id=uuid.uuid4(), username="del1", email="del1@x.com", hashed_password="x")
    db_session.add(owner)
    await db_session.flush()
    with pytest.raises(HTTPException) as exc:
        await delete_link(db_session, mock_redis, "nocode", owner)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_delete_link_forbidden_service(db_session, mock_redis):
    from fastapi import HTTPException
    owner = User(id=uuid.uuid4(), username="del2", email="del2@x.com", hashed_password="x")
    other = User(id=uuid.uuid4(), username="del3", email="del3@x.com", hashed_password="x")
    db_session.add(owner)
    db_session.add(other)
    link = Link(id=uuid.uuid4(), short_code="forbdel", original_url="https://x.com", owner_id=owner.id)
    db_session.add(link)
    await db_session.flush()
    with pytest.raises(HTTPException) as exc:
        await delete_link(db_session, mock_redis, "forbdel", other)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_search_links_cache_miss(db_session, mock_redis):
    link = Link(id=uuid.uuid4(), short_code="srch1", original_url="https://searchable.com")
    db_session.add(link)
    await db_session.flush()
    results = await search_links(db_session, mock_redis, "https://searchable.com")
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_cleanup_no_stale_links(db_session, mock_redis):
    owner = User(id=uuid.uuid4(), username="cln1", email="cln1@x.com", hashed_password="x")
    db_session.add(owner)
    await db_session.flush()
    count = await cleanup_links(db_session, mock_redis, 30, owner)
    assert count == 0


@pytest.mark.asyncio
async def test_get_expired_links_empty(db_session):
    # Just ensure the function runs with no expired links in a fresh session
    results = await get_expired_links(db_session, skip=0, limit=10)
    assert isinstance(results, list)


# --- dependencies.py ---

@pytest.mark.asyncio
async def test_get_current_user_no_token(client):
    resp = await client.delete("/links/testcode")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_invalid_token(client):
    resp = await client.delete("/links/testcode", headers={"Authorization": "Bearer invalid.token"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_optional_user_invalid_token(client):
    # Optional user with bad token should 401
    resp = await client.post(
        "/links/shorten",
        json={"original_url": "https://example.com"},
        headers={"Authorization": "Bearer bad.token.here"},
    )
    assert resp.status_code == 401


# --- exceptions.py ---

@pytest.mark.asyncio
async def test_exception_handler_directly():
    from fastapi import Request
    from fastapi.exceptions import HTTPException
    from src.exceptions import http_exception_handler

    scope = {"type": "http", "method": "GET", "path": "/", "query_string": b"",
             "headers": [], "app": None}
    request = Request(scope)
    exc = HTTPException(status_code=404, detail="not found")
    response = await http_exception_handler(request, exc)
    assert response.status_code == 404


# --- main.py root redirect ---

@pytest.mark.asyncio
async def test_root_redirect(client, test_link):
    resp = await client.get(f"/{test_link.short_code}", follow_redirects=False)
    assert resp.status_code == 302
