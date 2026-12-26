from __future__ import annotations


def test_register_and_token(context):
    client = context.client
    response = client.post("/auth/register", json={"username": "anna", "password": "s3cret"})
    assert response.status_code == 201
    assert response.json() == {"id": 1, "username": "anna"}

    duplicate = client.post("/auth/register", json={"username": "anna", "password": "s3cret"})
    assert duplicate.status_code == 400

    bad = client.post("/auth/token", data={"username": "anna", "password": "wrong!"})
    assert bad.status_code == 401

    ok = client.post("/auth/token", data={"username": "anna", "password": "s3cret"})
    assert ok.status_code == 200
    body = ok.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_delete_history_requires_jwt_and_admin(context):
    client = context.client
    assert client.delete("/history").status_code == 401

    client.post("/auth/register", json={"username": "ivan", "password": "s3cret"})
    token = client.post("/auth/token", data={"username": "ivan", "password": "s3cret"}).json()[
        "access_token"
    ]
    forbidden = client.delete("/history", headers={"Authorization": f"Bearer {token}"})
    assert forbidden.status_code == 403
