from httpx import AsyncClient

from tests.conftest import register_and_login


async def test_create_list_get_and_delete_post(client: AsyncClient) -> None:
    user, token = await register_and_login(client, username="alice", email="alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    create_res = await client.post(
        "/api/v1/posts",
        json={"content": "  Hello real-time world!  "},
        headers=headers,
    )
    assert create_res.status_code == 201
    post = create_res.json()
    assert post["content"] == "Hello real-time world!"
    assert post["author"]["username"] == "alice"
    assert post["like_count"] == 0
    assert post["liked_by_me"] is False

    list_res = await client.get("/api/v1/posts")
    assert list_res.status_code == 200
    feed = list_res.json()
    assert feed["total"] == 1
    assert feed["items"][0]["id"] == post["id"]

    get_res = await client.get(f"/api/v1/posts/{post['id']}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["author_id"] == user["id"]

    # Another user cannot delete Alice's post
    _, bob_token = await register_and_login(client, username="bob", email="bob@example.com")
    forbidden_res = await client.delete(
        f"/api/v1/posts/{post['id']}",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert forbidden_res.status_code == 403

    # Alice can delete her own post
    del_res = await client.delete(f"/api/v1/posts/{post['id']}", headers=headers)
    assert del_res.status_code == 204

    missing_res = await client.get(f"/api/v1/posts/{post['id']}")
    assert missing_res.status_code == 404


async def test_blank_post_rejected(client: AsyncClient) -> None:
    _, token = await register_and_login(client)
    res = await client.post(
        "/api/v1/posts",
        json={"content": "    "},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 422
