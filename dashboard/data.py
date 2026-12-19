"""Load, validate, filter, and summarize the supplied daily usage records."""
import json
from datetime import date
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "service-usage.json"
NUMERIC_FIELDS = ("requests", "errors", "p95_ms", "cost_usd")


@lru_cache(maxsize=1)
def load_records():
    with DATA_FILE.open(encoding="utf-8") as source:
        raw = json.load(source)

    cleaned = []
    issues = {"missing_latency": 0, "invalid_cost": 0, "invalid_rows": 0, "duplicates": 0}
    seen = set()
    for row in raw:
        try:
            item = dict(row)
            item["date"] = date.fromisoformat(item["date"])
            if not item.get("service") or item["requests"] <= 0 or item["errors"] < 0:
                raise ValueError("invalid count or service")
            key = (item["date"], item["service"])
            if key in seen:
                issues["duplicates"] += 1
                continue
            seen.add(key)
            if item.get("p95_ms") is None or item["p95_ms"] <= 0:
                item["p95_ms"] = None
                issues["missing_latency"] += 1
            if item.get("cost_usd") is None or item["cost_usd"] < 0:
                item["cost_usd"] = None
                issues["invalid_cost"] += 1
            cleaned.append(item)
        except (KeyError, TypeError, ValueError):
            issues["invalid_rows"] += 1

    # Impute missing latency with that service's median; keep the original count visible.
    for item in cleaned:
        if item["p95_ms"] is None:
            values = sorted(r["p95_ms"] for r in cleaned if r["service"] == item["service"] and r["p95_ms"] is not None)
            if values:
                middle = len(values) // 2
                item["p95_ms"] = values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2
    cleaned.sort(key=lambda r: (r["date"], r["service"]))
    return cleaned, issues


def filtered_records(service="", start="", end="", query=""):
    rows, _ = load_records()
    start_date = date.fromisoformat(start) if start else None
    end_date = date.fromisoformat(end) if end else None
    service, query = service.strip(), query.strip().lower()
    return [r for r in rows if (not service or r["service"] == service)
            and (not start_date or r["date"] >= start_date)
            and (not end_date or r["date"] <= end_date)
            and (not query or query in r["service"].lower() or query in r["region"].lower())]


def summarize(rows):
    if not rows:
        return {"requests": 0, "errors": 0, "error_rate": 0, "p95_ms": None, "cost_usd": 0, "services": 0, "days": 0}
    requests = sum(r["requests"] for r in rows)
    errors = sum(r["errors"] for r in rows)
    latency = [r["p95_ms"] for r in rows if r["p95_ms"] is not None]
    costs = [r["cost_usd"] for r in rows if r["cost_usd"] is not None]
    return {"requests": requests, "errors": errors, "error_rate": errors / requests * 100 if requests else 0,
            "p95_ms": sum(latency) / len(latency) if latency else None,
            "cost_usd": sum(costs), "services": len({r["service"] for r in rows}),
            "days": len({r["date"] for r in rows})}


def service_rollup(rows):
    services = sorted({r["service"] for r in rows})
    result = []
    for name in services:
        own = [r for r in rows if r["service"] == name]
        metrics = summarize(own)
        result.append({"service": name, "region": own[-1]["region"], **metrics,
                       "avg_p95_ms": metrics["p95_ms"]})
    return sorted(result, key=lambda r: r["error_rate"], reverse=True)


def worsening_service(rows):
    """Compare the latest seven days with the previous seven, using weighted error rates."""
    days = sorted({r["date"] for r in rows})
    if len(days) < 14:
        return None
    recent, previous = set(days[-7:]), set(days[-14:-7])
    trends = []
    for name in sorted({r["service"] for r in rows}):
        new = summarize([r for r in rows if r["service"] == name and r["date"] in recent])
        old = summarize([r for r in rows if r["service"] == name and r["date"] in previous])
        if old["requests"] and new["requests"]:
            delta = new["error_rate"] - old["error_rate"]
            trends.append((delta, name, old, new))
    if not trends:
        return None
    delta, name, old, new = max(trends)
    if delta <= 0.05:
        return None
    return {"service": name, "delta_pp": delta, "previous_rate": old["error_rate"], "recent_rate": new["error_rate"], "recent_p95_ms": new["p95_ms"]}
