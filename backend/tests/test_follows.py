from httpx import AsyncClient

from tests.conftest import register_and_login


async def test_follow_unfollow_idempotency_and_counts(client: AsyncClient) -> None:
    alice, alice_token = await register_and_login(
        client, username="alice", email="alice@example.com"
    )
    bob, bob_token = await register_and_login(
        client, username="bob", email="bob@example.com"
    )
    alice_headers = {"Authorization": f"Bearer {alice_token}"}

    # Alice cannot follow herself
    self_res = await client.post(
        f"/api/v1/users/{alice['id']}/follow",
        headers=alice_headers,
    )
    assert self_res.status_code == 400

    # Alice follows Bob twice -> idempotent, followers_count stays 1
    follow_res = await client.post(
        f"/api/v1/users/{bob['id']}/follow",
        headers=alice_headers,
    )
    assert follow_res.status_code == 200
    assert follow_res.json()["is_following"] is True
    assert follow_res.json()["followers_count"] == 1

    dup_follow_res = await client.post(
        f"/api/v1/users/{bob['id']}/follow",
        headers=alice_headers,
    )
    assert dup_follow_res.status_code == 200
    assert dup_follow_res.json()["followers_count"] == 1

    # Profile stats reflect follower & following counts
    bob_profile = await client.get(
        f"/api/v1/users/{bob['id']}",
        headers=alice_headers,
    )
    assert bob_profile.status_code == 200
    assert bob_profile.json()["followers_count"] == 1
    assert bob_profile.json()["is_following"] is True

    alice_profile = await client.get(f"/api/v1/users/{alice['id']}")
    assert alice_profile.status_code == 200
    assert alice_profile.json()["following_count"] == 1

    # Followers and following lists
    followers = await client.get(f"/api/v1/users/{bob['id']}/followers")
    assert followers.status_code == 200
    assert [u["username"] for u in followers.json()] == ["alice"]

    following = await client.get(f"/api/v1/users/{alice['id']}/following")
    assert following.status_code == 200
    assert [u["username"] for u in following.json()] == ["bob"]

    # Unfollow removes relationship cleanly
    unfollow_res = await client.delete(
        f"/api/v1/users/{bob['id']}/follow",
        headers=alice_headers,
    )
    assert unfollow_res.status_code == 200
    assert unfollow_res.json()["is_following"] is False
    assert unfollow_res.json()["followers_count"] == 0
    assert bob_token


async def test_following_feed_filter_and_author_flag(client: AsyncClient) -> None:
    _, alice_token = await register_and_login(
        client, username="alice", email="alice@example.com"
    )
    bob, bob_token = await register_and_login(
        client, username="bob", email="bob@example.com"
    )
    _, charlie_token = await register_and_login(
        client, username="charlie", email="charlie@example.com"
    )

    alice_headers = {"Authorization": f"Bearer {alice_token}"}

    await client.post(
        "/api/v1/posts",
        json={"content": "Bob post"},
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    await client.post(
        "/api/v1/posts",
        json={"content": "Charlie post"},
        headers={"Authorization": f"Bearer {charlie_token}"},
    )

    # Alice follows only Bob
    await client.post(f"/api/v1/users/{bob['id']}/follow", headers=alice_headers)

    # All feed shows both posts with author_is_following accurately set
    all_feed = await client.get("/api/v1/posts?feed=all", headers=alice_headers)
    assert all_feed.status_code == 200
    items_by_author = {item["author"]["username"]: item for item in all_feed.json()["items"]}
    assert items_by_author["bob"]["author_is_following"] is True
    assert items_by_author["charlie"]["author_is_following"] is False

    # Following feed shows only Bob's post
    following_feed = await client.get(
        "/api/v1/posts?feed=following",
        headers=alice_headers,
    )
    assert following_feed.status_code == 200
    assert following_feed.json()["total"] == 1
    assert following_feed.json()["items"][0]["author"]["username"] == "bob"


async def test_discover_unfollowed_users(client: AsyncClient) -> None:
    alice, alice_token = await register_and_login(
        client, username="alice", email="alice@example.com"
    )
    bob, _ = await register_and_login(
        client, username="bob", email="bob@example.com"
    )
    _, charlie_token = await register_and_login(
        client, username="charlie", email="charlie@example.com"
    )
    _, _ = await register_and_login(
        client, username="dave", email="dave@example.com"
    )

    alice_headers = {"Authorization": f"Bearer {alice_token}"}
    await client.post(f"/api/v1/users/{bob['id']}/follow", headers=alice_headers)
    # Charlie follows Alice (so Charlie is in Alice's followers list)
    await client.post(
        f"/api/v1/users/{alice['id']}/follow",
        headers={"Authorization": f"Bearer {charlie_token}"},
    )

    # only_unfollowed=true excludes alice (self) and bob (followed by alice)
    new_users = await client.get(
        "/api/v1/users?only_unfollowed=true",
        headers=alice_headers,
    )
    assert new_users.status_code == 200
    assert [u["username"] for u in new_users.json()] == ["dave", "charlie"]

    # exclude_connected=true excludes self, bob (following), and charlie (follower)
    unconnected = await client.get(
        "/api/v1/users?exclude_connected=true",
        headers=alice_headers,
    )
    assert unconnected.status_code == 200
    assert [u["username"] for u in unconnected.json()] == ["dave"]

    all_others = await client.get("/api/v1/users", headers=alice_headers)
    assert all_others.status_code == 200
    by_name = {u["username"]: u["is_following"] for u in all_others.json()}
    assert by_name == {"dave": False, "charlie": False, "bob": True}

    # When Alice follows back her follower (charlie), charlie appears in BOTH lists
    charlie_id = next(u["id"] for u in all_others.json() if u["username"] == "charlie")
    await client.post(f"/api/v1/users/{charlie_id}/follow", headers=alice_headers)

    alice_followers = await client.get(f"/api/v1/users/{alice['id']}/followers")
    alice_following = await client.get(f"/api/v1/users/{alice['id']}/following")
    assert [u["username"] for u in alice_followers.json()] == ["charlie"]
    assert {u["username"] for u in alice_following.json()} == {"bob", "charlie"}
