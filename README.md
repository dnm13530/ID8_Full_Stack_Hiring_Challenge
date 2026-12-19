# Pulse Ops

A small Django dashboard for a morning service health check. It serves a filtered usage API and turns 30 days of daily usage into weighted reliability, latency, and spend signals.

## Run it

Requires Python 3.10+.

```bash
python -m pip install -r requirements.txt
python manage.py runserver
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The service usage JSON is bundled at `data/service-usage.json`; the app reads it directly, so there is no database setup or secret configuration.

## API

- `GET /api/usage/` returns filtered records and a count.
- `GET /api/summary/` returns aggregate metrics, per-service rollups, and the recent trend callout.
- Both support `service`, `start`, `end`, and `q` query parameters. Search matches service and region.

## Data decisions

- A missing or non-positive p95 is imputed from that service's median p95; the dashboard reports how many values were imputed.
- A missing or negative cost is excluded from cost totals and reported. It does not affect request or reliability metrics.
- Duplicate service/date rows are ignored after the first occurrence. Rows without a service or with invalid request/error counts are skipped.
- Error rate is calculated as total errors divided by total requests, so high-volume days and services have the right weight. Latency is shown as the mean of daily service p95 values, not as a fleet-wide percentile.
- The trend callout compares the latest seven observed dates against the prior seven and flags the largest error-rate increase.

## Check the data handling

```bash
python manage.py test
```

## What I would change with more time

For a production dashboard, I would replace the in-memory JSON loader with a small persisted ingestion layer, then add freshness monitoring and service-specific latency/error objectives so “healthy” reflects each service's actual SLO.

## Submission notes

Built with Django templates and a small JSON API. I used a coding agent to inspect the brief and data, implement the cleanup and aggregates, and shape the dashboard; I reviewed the resulting assumptions and added focused tests. Before publishing, add this project to a public repository and verify the repository is visible without authentication.
