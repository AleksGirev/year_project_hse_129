from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


class CheckError(RuntimeError):
    pass


@dataclass
class Context:
    base: str
    timeout: float
    k: int
    token: str = ""
    username: str = ""
    password: str = ""
    movie_id: int = 0


def api_request(
    method: str,
    url: str,
    ctx: Context,
    *,
    json_body: dict[str, Any] | None = None,
    form: dict[str, str] | None = None,
    auth: bool = False,
) -> tuple[int, Any]:
    headers: dict[str, str] = {}
    if auth:
        if not ctx.token:
            raise CheckError(f"{url}: missing JWT for authorized request")
        headers["Authorization"] = f"Bearer {ctx.token}"
    data: bytes | None = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif form is not None:
        data = urllib.parse.urlencode(form).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=ctx.timeout) as response:
            status = response.status
            raw = response.read()
    except urllib.error.HTTPError as err:
        status = err.code
        raw = err.read()
    except urllib.error.URLError as err:
        raise CheckError(f"{url}: service unreachable ({err.reason})") from err
    payload: Any = json.loads(raw.decode("utf-8")) if raw else {}
    return status, payload


def expect_status(url: str, status: int, want: int, payload: Any) -> Any:
    if status != want:
        raise CheckError(f"{url}: expected {want}, got {status} ({payload})")
    return payload


def expect_list(payload: Any, key: str, url: str) -> list[Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get(key), list):
        raise CheckError(f"{url}: response has no {key} list")
    items: list[Any] = payload[key]
    return items


def check_health(ctx: Context) -> str:
    url = f"{ctx.base}/health"
    status, payload = api_request("GET", url, ctx)
    expect_status(url, status, 200, payload)
    ok = (
        payload.get("status") == "ok"
        and bool(payload.get("model_loaded"))
        and payload.get("database") == "ok"
    )
    if not ok:
        raise CheckError(f"{url}: service answered but is not ready: {payload}")
    return "all green"


def check_info(ctx: Context) -> str:
    url = f"{ctx.base}/info"
    status, payload = api_request("GET", url, ctx)
    expect_status(url, status, 200, payload)
    model = payload.get("active_model") if isinstance(payload, dict) else None
    if not isinstance(model, dict) or not model.get("metrics"):
        raise CheckError(f"{url}: no active model or metrics")
    return f"active model {model.get('version')}"


def check_models(ctx: Context) -> str:
    url = f"{ctx.base}/models"
    status, payload = api_request("GET", url, ctx)
    expect_status(url, status, 200, payload)
    return "model list fetched"


def check_popular(ctx: Context) -> str:
    url = f"{ctx.base}/popular?k={ctx.k}"
    status, payload = api_request("GET", url, ctx)
    expect_status(url, status, 200, payload)
    items = expect_list(payload, "items", url)
    if not items:
        raise CheckError(f"{url}: empty movie list")
    first = items[0]
    if not isinstance(first, dict) or not isinstance(first.get("movie_id"), int):
        raise CheckError(f"{url}: movie without movie_id")
    ctx.movie_id = int(first["movie_id"])
    return f"{len(items)} movies, using movie_id={ctx.movie_id} for next steps"


def check_similar(ctx: Context) -> str:
    url = f"{ctx.base}/movies/{ctx.movie_id}/similar?k={ctx.k}"
    status, payload = api_request("GET", url, ctx)
    expect_status(url, status, 200, payload)
    items = expect_list(payload, "items", url)
    return f"{len(items)} similar movies"


def check_register(ctx: Context) -> str:
    ctx.username = f"smoke_{int(time.time() * 1000)}"
    ctx.password = "smoke_pass_42"
    url = f"{ctx.base}/auth/register"
    status, payload = api_request(
        "POST", url, ctx, json_body={"username": ctx.username, "password": ctx.password}
    )
    expect_status(url, status, 201, payload)
    return f"user {ctx.username} created"


def check_token(ctx: Context) -> str:
    url = f"{ctx.base}/auth/token"
    status, payload = api_request(
        "POST", url, ctx, form={"username": ctx.username, "password": ctx.password}
    )
    expect_status(url, status, 200, payload)
    token = payload.get("access_token") if isinstance(payload, dict) else None
    if not isinstance(token, str) or not token:
        raise CheckError(f"{url}: response has no access_token")
    ctx.token = token
    return "JWT received"


def check_forward(ctx: Context) -> str:
    url = f"{ctx.base}/forward"
    status, payload = api_request(
        "POST",
        url,
        ctx,
        json_body={"liked_items": [{"movie_id": ctx.movie_id, "rating": 5.0}], "k": 3},
        auth=True,
    )
    expect_status(url, status, 200, payload)
    items = expect_list(payload, "items", url)
    if payload.get("source") != "new":
        raise CheckError(f"{url}: expected source=new for a new user")
    if len(items) != 3:
        raise CheckError(f"{url}: expected 3 items, got {len(items)}")
    excluded = [
        item["movie_id"]
        for item in items
        if isinstance(item, dict) and item.get("movie_id") == ctx.movie_id
    ]
    if excluded:
        raise CheckError(f"{url}: already-rated movie leaked into recommendations")
    return "3 recs for the new user"


def check_history(ctx: Context) -> str:
    url = f"{ctx.base}/history?limit=5"
    status, payload = api_request("GET", url, ctx, auth=True)
    expect_status(url, status, 200, payload)
    items = expect_list(payload, "items", url)
    sources = {item.get("source") for item in items if isinstance(item, dict)}
    if "new" not in sources:
        raise CheckError(f"{url}: latest prediction entry not found")
    return f"{len(items)} entries, ours is there"


def check_stats(ctx: Context) -> str:
    url = f"{ctx.base}/stats"
    status, payload = api_request("GET", url, ctx)
    expect_status(url, status, 200, payload)
    routes = expect_list(payload, "routes", url)
    forward_calls = [
        row.get("calls")
        for row in routes
        if isinstance(row, dict) and row.get("route") == "/forward" and row.get("method") == "POST"
    ]
    if not forward_calls:
        raise CheckError(f"{url}: no data for POST /forward calls")
    return "call stats collected"


def check_no_token(ctx: Context) -> str:
    url = f"{ctx.base}/history"
    status, payload = api_request("DELETE", url, ctx)
    expect_status(url, status, 401, payload)
    return "401 as expected"


def check_not_admin(ctx: Context) -> str:
    url = f"{ctx.base}/history"
    status, payload = api_request("DELETE", url, ctx, auth=True)
    expect_status(url, status, 403, payload)
    return "403 as expected"


CHECKS: list[tuple[str, Callable[[Context], str]]] = [
    ("health", check_health),
    ("info", check_info),
    ("models", check_models),
    ("popular", check_popular),
    ("similar", check_similar),
    ("auth_register", check_register),
    ("auth_token", check_token),
    ("forward", check_forward),
    ("history", check_history),
    ("stats", check_stats),
    ("history_401", check_no_token),
    ("history_403", check_not_admin),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Healthcheck for the movie recommender service")
    parser.add_argument("--base-url", default="http://localhost:8000", help="service base URL")
    parser.add_argument("--timeout", type=float, default=30.0, help="request timeout, seconds")
    parser.add_argument(
        "--k", type=int, default=5, help="number of movies to ask from list endpoints"
    )
    args = parser.parse_args()

    ctx = Context(base=args.base_url.rstrip("/"), timeout=args.timeout, k=args.k)
    print(f"Checking service at {ctx.base}")
    passed = 0
    failed = 0
    for name, fn in CHECKS:
        try:
            detail = fn(ctx)
        except CheckError as err:
            failed += 1
            print(f"[FAIL] {name:<16} {err}")
            continue
        except Exception as err:
            failed += 1
            print(f"[FAIL] {name:<16} unexpected error: {err}")
            continue
        passed += 1
        print(f"[ OK ] {name:<16} {detail}")
    print(f"RESULT: passed={passed}, failed={failed} of {passed + failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
