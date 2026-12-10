from httpx import AsyncClient

from tests.conftest import register_and_login


async def test_register_login_and_me(client: AsyncClient) -> None:
    user, token = await register_and_login(
        client,
        username="sudhanshu",
        email="Sudhanshu@Example.com",
        password="strongpassword",
    )
    assert user["username"] == "sudhanshu"
    assert user["email"] == "sudhanshu@example.com"
    assert "hashed_password" not in user

    me_res = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["id"] == user["id"]

    # Login by username also works
    login_username = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "sudhanshu", "password": "strongpassword"},
    )
    assert login_username.status_code == 200
    assert "access_token" in login_username.json()


async def test_duplicate_registration_rejected(client: AsyncClient) -> None:
    await register_and_login(client, username="bob", email="bob@example.com")

    dup_email = await client.post(
        "/api/v1/auth/register",
        json={"username": "bob2", "email": "bob@example.com", "password": "secret123"},
    )
    assert dup_email.status_code == 409

    dup_user = await client.post(
        "/api/v1/auth/register",
        json={"username": "bob", "email": "bob2@example.com", "password": "secret123"},
    )
    assert dup_user.status_code == 409


async def test_invalid_credentials_and_protected_route(client: AsyncClient) -> None:
    await register_and_login(client, username="charlie", email="charlie@example.com")

    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "charlie@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    unauth_me = await client.get("/api/v1/users/me")
    assert unauth_me.status_code == 401

    bad_token_me = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert bad_token_me.status_code == 401
