import pytest


@pytest.mark.asyncio
async def test_create_link_anonymous(client):
    resp = await client.post("/links/shorten", json={"original_url": "https://example.com"})
    assert resp.status_code == 201
    data = resp.json()
    assert "short_code" in data
    assert data["original_url"].rstrip("/") == "https://example.com"
    assert data["owner_id"] is None


@pytest.mark.asyncio
async def test_create_link_authenticated(client, test_user):
    headers = {"Authorization": f"Bearer {test_user['token']}"}
    resp = await client.post(
        "/links/shorten",
        json={"original_url": "https://example.com/auth"},
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["owner_id"] == str(test_user["user"].id)


@pytest.mark.asyncio
async def test_create_link_custom_alias(client, test_user):
    headers = {"Authorization": f"Bearer {test_user['token']}"}
    resp = await client.post(
        "/links/shorten",
        json={"original_url": "https://example.com/custom", "custom_alias": "myalias"},
        headers=headers,
    )
    assert resp.status_code == 201
    assert resp.json()["short_code"] == "myalias"


@pytest.mark.asyncio
async def test_create_link_duplicate_alias(client, test_user, test_link):
    headers = {"Authorization": f"Bearer {test_user['token']}"}
    resp = await client.post(
        "/links/shorten",
        json={"original_url": "https://other.com", "custom_alias": "testcode"},
        headers=headers,
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_update_link_owner(client, test_user, test_link):
    headers = {"Authorization": f"Bearer {test_user['token']}"}
    resp = await client.put(
        f"/links/{test_link.short_code}",
        json={"original_url": "https://updated.com"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["original_url"].rstrip("/") == "https://updated.com"


@pytest.mark.asyncio
async def test_update_link_not_owner(client, db_session, test_link):
    from src.auth.utils import create_jwt, hash_password
    from src.models.user import User
    import uuid

    other = User(
        id=uuid.uuid4(),
        username="other2",
        email="other2@x.com",
        hashed_password=hash_password("p"),
    )
    db_session.add(other)
    await db_session.flush()

    token = create_jwt(str(other.id))
    headers = {"Authorization": f"Bearer {token}"}
    resp = await client.put(
        f"/links/{test_link.short_code}",
        json={"original_url": "https://hacked.com"},
        headers=headers,
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_delete_link_owner(client, test_user, test_link):
    headers = {"Authorization": f"Bearer {test_user['token']}"}
    resp = await client.delete(f"/links/{test_link.short_code}", headers=headers)
    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_link_not_found(client, test_user):
    headers = {"Authorization": f"Bearer {test_user['token']}"}
    resp = await client.delete("/links/doesnotexist", headers=headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_link_not_found(client, test_user):
    headers = {"Authorization": f"Bearer {test_user['token']}"}
    resp = await client.put(
        "/links/doesnotexist",
        json={"original_url": "https://example.com"},
        headers=headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_create_link_requires_valid_url(client):
    resp = await client.post("/links/shorten", json={"original_url": "not-a-url"})
    assert resp.status_code == 422
