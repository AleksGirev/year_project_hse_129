from __future__ import annotations


def test_forward_requires_exactly_one_target(context):
    client = context.client
    assert client.post("/forward", json={}).status_code == 422
    assert (
        client.post(
            "/forward",
            json={"user_id": 1, "liked_items": [{"movie_id": 10, "rating": 5.0}]},
        ).status_code
        == 422
    )


def test_forward_rejects_k_out_of_range(context):
    client = context.client
    assert client.post("/forward", json={"user_id": 1, "k": 51}).status_code == 422
    assert client.post("/forward", json={"user_id": 1, "k": 0}).status_code == 422


def test_forward_rejects_bad_rating(context):
    client = context.client
    response = client.post(
        "/forward",
        json={"liked_items": [{"movie_id": 10, "rating": 7.0}]},
    )
    assert response.status_code == 422
