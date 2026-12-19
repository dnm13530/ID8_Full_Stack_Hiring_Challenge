from datetime import date
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.dateparse import parse_date
from .data import filtered_records, load_records, service_rollup, summarize, worsening_service


def _filters(request):
    service = request.GET.get("service", "")
    query = request.GET.get("q", "")
    start = request.GET.get("start", "")
    end = request.GET.get("end", "")
    start_date, end_date = parse_date(start) if start else None, parse_date(end) if end else None
    if start and not start_date or end and not end_date or (start_date and end_date and start_date > end_date):
        return service, query, "", "", "Choose valid dates and make sure the start is before the end."
    return service, query, start, end, ""


def dashboard(request):
    service, query, start, end, error = _filters(request)
    rows = filtered_records(service, start, end, query) if not error else []
    all_rows, issues = load_records()
    services = sorted({r["service"] for r in all_rows})
    ordered_dates = sorted({r["date"] for r in all_rows})
    return render(request, "dashboard/index.html", {
        "rows": rows, "rollup": service_rollup(rows), "summary": summarize(rows),
        "alert": worsening_service(rows), "services": services, "issues": issues,
        "min_date": ordered_dates[0].isoformat(), "max_date": ordered_dates[-1].isoformat(),
        "service": service, "query": query, "start": start, "end": end, "error": error,
        "last_date": max((r["date"] for r in rows), default=None),
    })


def usage_api(request):
    service, query, start, end, error = _filters(request)
    if error:
        return JsonResponse({"error": error}, status=400)
    rows = filtered_records(service, start, end, query)
    return JsonResponse({"count": len(rows), "records": [{**r, "date": r["date"].isoformat()} for r in rows]})


def summary_api(request):
    service, query, start, end, error = _filters(request)
    if error:
        return JsonResponse({"error": error}, status=400)
    rows = filtered_records(service, start, end, query)
    return JsonResponse({"summary": summarize(rows), "services": service_rollup(rows), "alert": worsening_service(rows)})
