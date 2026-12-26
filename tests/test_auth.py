from __future__ import annotations

from app.core.security import hash_password
from app.db.models import User


def test_register_rejects_password_over_bcrypt_limit(context):
    client = context.client
    too_long = client.post("/auth/register", json={"username": "bak", "password": "a" * 73})
    assert too_long.status_code == 422

    ok = client.post("/auth/register", json={"username": "bak", "password": "a" * 72})
    assert ok.status_code == 201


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


def test_admin_delete_history_succeeds(context):
    client = context.client
    client.post("/forward", json={"liked_items": [{"movie_id": 10, "rating": 5.0}], "k": 1})

    session = context.session_factory()
    session.add(User(username="root", password_hash=hash_password("s3cret"), is_admin=True))
    session.commit()
    session.close()

    token = client.post("/auth/token", data={"username": "root", "password": "s3cret"}).json()[
        "access_token"
    ]
    deleted = client.delete("/history", headers={"Authorization": f"Bearer {token}"})
    assert deleted.status_code == 204

    history = client.get("/history").json()
    assert history["total"] == 0
    assert history["items"] == []
