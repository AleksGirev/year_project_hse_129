# ruff: noqa: RUF001
from __future__ import annotations

import argparse
import sys
from typing import Any

from app.check import CHECKS, CheckError, Context, api_request, expect_list, expect_status

DEFAULT_LIKES = "318:5, 50:4.5"


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    answer = input(f"{prompt}{suffix}: ").strip()
    return answer if answer else default


def ask_int(prompt: str, default: int) -> int:
    raw = ask(prompt, str(default))
    try:
        value = int(raw)
    except ValueError:
        print(f"  ввёдите число, сейчас будет {default}")
        value = default
    return value


def banner(title: str) -> None:
    print(f"\n— {title} " + "─" * max(4, 50 - len(title)))


def kv(rows: list[tuple[str, Any]]) -> None:
    width = max(len(key) for key, _ in rows)
    for key, value in rows:
        print(f"  {key.ljust(width)}  {value}")


def show_items(items: list[Any]) -> None:
    if not items:
        print("  список пуст")
        return
    for number, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            print(f"  {number:>2}. {item}")
            continue
        title = item.get("title", "")
        score = item.get("score")
        movie_id = item.get("movie_id")
        tail = f"  ·  оценка модели ~{score:.3f}" if isinstance(score, (int, float)) else ""
        print(f"  {number:>2}. [{movie_id}]  {title}{tail}")


def api_or_touch(method: str, path: str, ctx: Context, /, **kwargs: Any) -> Any:
    status, payload = api_request(method, f"{ctx.base}{path}", ctx, **kwargs)
    return status, payload


def cmd_health(ctx: Context) -> None:
    banner("Состояние сервиса — GET /health")
    status, payload = api_or_touch("GET", "/health", ctx)
    if status != 200:
        print(f"  ошибка {status}: {payload}")
        return
    kv(
        [
            ("статус", payload.get("status")),
            ("модель загружена", "да" if payload.get("model_loaded") else "нет"),
            ("база данных", payload.get("database")),
        ]
    )


def cmd_info(ctx: Context) -> None:
    banner("Информация — GET /info")
    status, payload = api_or_touch("GET", "/info", ctx)
    if status != 200:
        print(f"  ошибка {status}: {payload}")
        return
    model = payload.get("active_model") if isinstance(payload, dict) else None
    if not isinstance(model, dict):
        print("  активная модель не описана")
        return
    kv(
        [
            ("сервис", payload.get("service")),
            ("описание", payload.get("description")),
            ("версия модели", model.get("version")),
            ("название", model.get("name")),
            ("данные", model.get("dataset_version")),
        ]
    )
    print("\n  Метрики качества:")
    rows = [(key, f"{value:.4f}") for key, value in (model.get("metrics") or {}).items()]
    kv(rows or [("—", "нет")])
    print("\n  Параметры модели:")
    rows = [(key, value) for key, value in (model.get("params") or {}).items()]
    kv(rows or [("—", "нет")])


def cmd_models(ctx: Context) -> None:
    banner("Версии модели — GET /models")
    status, payload = api_or_touch("GET", "/models", ctx)
    if status != 200:
        print(f"  ошибка {status}: {payload}")
        return
    rows_list = payload if isinstance(payload, list) else []
    if not rows_list:
        print("  моделей нет")
        return
    for row in rows_list:
        if not isinstance(row, dict):
            continue
        metrics = row.get("metrics")
        metric_list = metrics if isinstance(metrics, list) else []
        metric_text = ", ".join(
            f"{m.get('name')}={m.get('value'):.4f}" for m in metric_list if isinstance(m, dict)
        )
        kv(
            [
                ("версия", row.get("version")),
                ("название", row.get("name")),
                ("активная", "да" if row.get("is_active") else "нет"),
                ("данные", row.get("dataset_version")),
                ("метрики", metric_text or "—"),
            ]
        )
        print()


def cmd_popular(ctx: Context) -> list[Any]:
    banner("Популярные фильмы — GET /popular")
    k = ask_int("сколько фильмов показать", ctx.k)
    status, payload = api_or_touch("GET", f"/popular?k={k}", ctx)
    expect_status(f"/popular?k={k}", status, 200, payload)
    items = expect_list(payload, "items", f"{ctx.base}/popular")
    show_items(items)
    return items


def cmd_similar(ctx: Context) -> None:
    banner("Похожие фильмы — GET /movies/{movie_id}/similar")
    movie_id = ask_int("id фильма", ctx.movie_id or 318)
    k = ask_int("сколько фильмов показать", ctx.k)
    status, payload = api_or_touch("GET", f"/movies/{movie_id}/similar?k={k}", ctx)
    expect_status(f"/movies/{movie_id}/similar", status, 200, payload)
    show_items(expect_list(payload, "items", f"{ctx.base}/movies/{movie_id}/similar"))


def cmd_register(ctx: Context) -> None:
    banner("Регистрация и вход — POST /auth/register + /auth/token")
    username = ask("имя пользователя", f"cli_{len(ctx.username) + 1}")
    password = ask("пароль", "cli_pass_42")
    status, payload = api_or_touch(
        "POST", "/auth/register", ctx, json_body={"username": username, "password": password}
    )
    if status not in (200, 201):
        print(f"  регистрация: ошибка {status}: {payload}")
        return
    print(f"  регистрация: пользователь {username} создан")
    status, payload = api_or_touch(
        "POST", "/auth/token", ctx, form={"username": username, "password": password}
    )
    expect_status("/auth/token", status, 200, payload)
    token = payload.get("access_token") if isinstance(payload, dict) else None
    if not isinstance(token, str) or not token:
        raise CheckError(f"{ctx.base}/auth/token: в ответе нет access_token")
    ctx.token = token
    ctx.username = username
    ctx.password = password
    print(f"  вход: токен получен, пользователь {username}")


def parse_likes(raw: str) -> list[dict[str, Any]]:
    likes: list[dict[str, Any]] = []
    for part in raw.split(","):
        piece = part.strip()
        if not piece:
            continue
        movie_id_text, _, rating_text = piece.partition(":")
        likes.append({"movie_id": int(movie_id_text), "rating": float(rating_text or 4.0)})
    return likes


def cmd_forward(ctx: Context) -> None:
    banner("Рекомендации новому пользователю — POST /forward")
    if not ctx.token:
        print("  вы ещё не вошли, сначала пройдите пункт меню «Регистрация и вход» (7)")
        return
    raw = ask("оценки в формате id:оценка через запятую", DEFAULT_LIKES)
    try:
        likes = parse_likes(raw)
    except ValueError:
        print("  не разобрал ввод, пример корректного значения: 318:5, 50:4.5")
        return
    if not likes:
        print("  нужно хотя бы пара id:оценка")
        return
    k = ask_int("сколько фильмов рекомендовать", 10)
    status, payload = api_or_touch(
        "POST", "/forward", ctx, json_body={"liked_items": likes, "k": k}, auth=True
    )
    expect_status("/forward", status, 200, payload)
    items = expect_list(payload, "items", f"{ctx.base}/forward")
    print(f"\n  Вот что подобрала модель (режим: {payload.get('source')}):")
    show_items(items)


def cmd_history(ctx: Context) -> None:
    banner("История выдач — GET /history")
    if not ctx.token:
        print("  нужен вход (пункт меню 7)")
        return
    limit = ask_int("сколько записей показать", 5)
    status, payload = api_or_touch("GET", f"/history?limit={limit}", ctx, auth=True)
    expect_status(f"/history?limit={limit}", status, 200, payload)
    entries = expect_list(payload, "items", f"{ctx.base}/history")
    if not entries:
        print("  история пуста")
        return
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        kv(
            [
                ("выдача", f"#{entry.get('id')} от {entry.get('created_at')}"),
                ("кому", entry.get("user_id") or "новый пользователь"),
                ("режим", entry.get("source")),
                ("сколько фильмов", entry.get("k")),
            ]
        )
        show_items(entry.get("items") or [])
        print()


def cmd_stats(ctx: Context) -> None:
    banner("Статистика вызовов — GET /stats")
    status, payload = api_or_touch("GET", "/stats", ctx)
    if status != 200:
        print(f"  ошибка {status}: {payload}")
        return
    routes = expect_list(payload, "routes", f"{ctx.base}/stats")
    if not routes:
        print("  пока заходов не было")
        return
    header = (
        f"  {'метод':<7} {'путь':<16} {'вызовы':>7} "
        f"{'2xx':>5} {'4xx':>5} {'p50':>7} {'p90':>7} {'p99':>7}"
    )
    print(" " + "─" * (len(header) - 1))
    print(header)
    print(" " + "─" * (len(header) - 1))
    for row in routes:
        if not isinstance(row, dict):
            continue
        latency = row.get("latency_ms") or {}
        line = (
            f"  {row.get('method')!s:<7} {row.get('route')!s:<16} "
            f"{row.get('calls')!s:>7} {row.get('status_2xx')!s:>5} {row.get('status_4xx')!s:>5}"
        )
        tail = f"{latency.get('p50', 0):>7.1f} {latency.get('p90', 0):>7.1f}"
        tail += f" {latency.get('p99', 0):>7.1f}"
        print(f"{line} {tail}")


def cmd_all(ctx: Context) -> None:
    banner("Быстрая проверка всех функций")
    passed = 0
    failed = 0
    for name, fn in CHECKS:
        try:
            detail = fn(ctx)
        except CheckError as err:
            failed += 1
            print(f"  [FAIL] {name:<16} {err}")
            continue
        except Exception as err:
            failed += 1
            print(f"  [FAIL] {name:<16} непредвиденная ошибка: {err}")
            continue
        passed += 1
        print(f"  [ OK ] {name:<16} {detail}")
    verdict = "все проверки зелёные" if failed == 0 else "есть проблемы"
    print(f"\n  ИТОГ: пройдено {passed}, сбоев {failed} — {verdict}")


def cmd_url(ctx: Context) -> None:
    banner("Адрес сервиса")
    value = ask("новый адрес", ctx.base)
    ctx.base = value.rstrip("/")
    print(f"  теперь проверяем: {ctx.base}")


MENU = """
 1) Быстрая проверка всех функций        7)  Регистрация и вход
 2) Состояние сервиса   (/health)       8)  Рекомендации новому пользователю
 3) Информация о модели (/info)          9)  История выдач (/history)
 4) Список моделей      (/models)        10) Статистика вызовов (/stats)
 5) Популярные фильмы   (/popular)       11) Сменить адрес сервиса
 6) Похожие фильмы      (/similar)
 0) Выход
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Терминальное приложение для проверки сервиса")
    parser.add_argument("--base-url", default="http://localhost:8000", help="адрес сервиса")
    parser.add_argument("--timeout", type=float, default=30.0, help="тайм-аут запроса, сек")
    parser.add_argument("--k", type=int, default=5, help="дефолт для списков фильмов")
    args = parser.parse_args()

    ctx = Context(base=args.base_url.rstrip("/"), timeout=args.timeout, k=args.k)
    print("Терминальный клиент сервиса рекомендаций")
    print(f"Адрес сервиса: {ctx.base}")
    print("Для выбора пункта введите номер и нажмите Enter.")

    actions: dict[str, Any] = {
        "1": cmd_all,
        "2": cmd_health,
        "3": cmd_info,
        "4": cmd_models,
        "5": cmd_popular,
        "6": cmd_similar,
        "7": cmd_register,
        "8": cmd_forward,
        "9": cmd_history,
        "10": cmd_stats,
        "11": cmd_url,
    }
    while True:
        print(MENU)
        try:
            choice = input("Выберите пункт: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nВыход из приложения.")
            return 0
        if choice == "0":
            print("Выход из приложения.")
            return 0
        action = actions.get(choice)
        if action is None:
            print("Такого пункта нет — введите число от 0 до 11")
            continue
        try:
            action(ctx)
        except CheckError as err:
            print(f"\nПроверка не прошла: {err}")
        except SystemExit:
            raise
        except KeyboardInterrupt:
            print("\nПрервано, возвращаемся в меню.")
        except Exception as err:
            print(f"\nЧто-то пошло не так: {err}")


if __name__ == "__main__":
    sys.exit(main())
