import pytest


@pytest.mark.asyncio
async def test_register_success(client):
    resp = await client.post("/auth/register", json={
        "username": "newuser",
        "email": "new@example.com",
        "password": "securepass",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["username"] == "newuser"
    assert data["email"] == "new@example.com"
    assert "id" in data


@pytest.mark.asyncio
async def test_register_duplicate(client, test_user):
    resp = await client.post("/auth/register", json={
        "username": "testuser",
        "email": "other@example.com",
        "password": "pass",
    })
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_register_duplicate_email(client, test_user):
    resp = await client.post("/auth/register", json={
        "username": "otherusername",
        "email": "test@example.com",
        "password": "pass",
    })
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_login_success(client, test_user):
    resp = await client.post("/auth/login", json={
        "username": "testuser",
        "password": "password123",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client, test_user):
    resp = await client.post("/auth/login", json={
        "username": "testuser",
        "password": "wrongpassword",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_nonexistent_user(client):
    resp = await client.post("/auth/login", json={
        "username": "nobody",
        "password": "pass",
    })
    assert resp.status_code == 401
