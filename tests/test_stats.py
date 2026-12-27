from __future__ import annotations


def test_stats_collects_route_activity(context):
    client = context.client
    for _ in range(3):
        assert (
            client.post(
                "/forward",
                json={"liked_items": [{"movie_id": 10, "rating": 5.0}], "k": 2},
            ).status_code
            == 200
        )
    response = client.get("/stats")
    assert response.status_code == 200
    body = response.json()
    assert body["period"]["from"].endswith("Z")
    assert body["period"]["to"].endswith("Z")
    routes = {entry["route"]: entry for entry in body["routes"]}
    forward = routes["/forward"]
    assert forward["method"] == "POST"
    assert forward["calls"] == 3
    assert forward["status_2xx"] == 3
    latency = forward["latency_ms"]
    assert {"p50", "p90", "p99"} == set(latency)
    assert all(latency[key] >= 0 for key in latency)
