from __future__ import annotations


def test_new_user_forward_saves_history(context):
    client = context.client
    client.post("/auth/register", json={"username": "pavel", "password": "s3cret"})
    token = client.post("/auth/token", data={"username": "pavel", "password": "s3cret"}).json()[
        "access_token"
    ]

    response = client.post(
        "/forward",
        json={"liked_items": [{"movie_id": 10, "rating": 5.0}], "k": 3},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["model_version"] == "v1"
    assert body["source"] == "new"
    assert len(body["items"]) == 3
    assert all(item["movie_id"] != 10 for item in body["items"])

    history = client.get("/history").json()
    assert history["total"] == 1
    entry = history["items"][0]
    assert entry["source"] == "new"
    assert entry["user_id"] is None
    assert entry["k"] == 3
    assert len(entry["items"]) == 3


def test_existing_user_forward_saves_history(context):
    client = context.client
    response = client.post("/forward", json={"user_id": 2, "k": 3})
    assert response.status_code == 200
    body = response.json()
    assert body["model_version"] == "v1"
    assert body["source"] == "existing"
    assert len(body["items"]) == 3
    assert all(item["movie_id"] != 30 for item in body["items"])

    history = client.get("/history").json()
    assert history["total"] == 1
    entry = history["items"][0]
    assert entry["source"] == "existing"
    assert entry["user_id"] == 2
    assert entry["k"] == 3
    assert len(entry["items"]) == 3
