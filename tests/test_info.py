from __future__ import annotations


def test_info_returns_service_and_model(context):
    client = context.client
    response = client.get("/info")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "Movie Recommender API"
    assert body["active_model"]["version"] == "v1"
    assert body["active_model"]["params"]["lambda"] == 10.0
    assert body["active_model"]["metrics"] == {"Recall@10": 0.5}


def test_health_reports_ready(context):
    client = context.client
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "model_loaded": True, "database": "ok"}
