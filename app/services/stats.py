from __future__ import annotations

from collections import defaultdict

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ApiCall
from app.schemas.stats import LatencyStats, RouteStats, StatsPeriod, StatsResponse


def collect_stats(db: Session) -> StatsResponse:
    calls = list(db.scalars(select(ApiCall)).all())
    if not calls:
        return StatsResponse(period=StatsPeriod(), routes=[])
    grouped: dict[tuple[str, str], list[ApiCall]] = defaultdict(list)
    for call in calls:
        grouped[(call.route, call.method)].append(call)
    routes = []
    for (route, method), entries in grouped.items():
        durations = np.array([entry.duration_ms for entry in entries], dtype=np.float64)
        p50, p90, p99 = np.percentile(durations, [50, 90, 99])
        statuses = [entry.status_code for entry in entries]
        routes.append(
            RouteStats(
                route=route,
                method=method,
                calls=len(entries),
                status_2xx=sum(200 <= code < 300 for code in statuses),
                status_4xx=sum(400 <= code < 500 for code in statuses),
                latency_ms=LatencyStats(
                    p50=round(float(p50), 2),
                    p90=round(float(p90), 2),
                    p99=round(float(p99), 2),
                ),
            )
        )
    routes.sort(key=lambda entry: entry.calls, reverse=True)
    created = [call.created_at for call in calls]
    return StatsResponse(
        period=StatsPeriod(from_=min(created), to=max(created)),
        routes=routes,
    )
