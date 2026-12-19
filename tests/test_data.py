from datetime import date, timedelta
from django.test import SimpleTestCase
from dashboard.data import load_records, summarize, filtered_records, worsening_service


class DataHandlingTests(SimpleTestCase):
    def test_source_issues_are_safely_handled(self):
        rows, issues = load_records()
        self.assertEqual(len(rows), 240)
        self.assertEqual(issues["missing_latency"], 2)
        self.assertEqual(issues["invalid_cost"], 1)
        self.assertTrue(all(row["p95_ms"] is not None for row in rows))
        self.assertTrue(all(row["cost_usd"] is None or row["cost_usd"] >= 0 for row in rows))

    def test_summary_uses_weighted_error_rate_and_excludes_invalid_cost(self):
        rows = [
            {"date": date(2026, 10, 1), "service": "a", "region": "r", "requests": 100, "errors": 10, "p95_ms": 100, "cost_usd": 5},
            {"date": date(2026, 10, 1), "service": "b", "region": "r", "requests": 900, "errors": 9, "p95_ms": 200, "cost_usd": None},
        ]
        result = summarize(rows)
        self.assertAlmostEqual(result["error_rate"], 1.9)
        self.assertEqual(result["cost_usd"], 5)
        self.assertEqual(result["requests"], 1000)

    def test_service_and_date_filters(self):
        rows = filtered_records(service="search", start="2026-10-01", end="2026-10-03")
        self.assertTrue(rows)
        self.assertTrue(all(row["service"] == "search" and row["date"] <= date(2026, 10, 3) for row in rows))

    def test_worsening_detection_compares_two_seven_day_windows(self):
        rows = []
        first = date(2026, 10, 1)
        for offset in range(14):
            rows.append({"date": first + timedelta(days=offset), "service": "search", "region": "r",
                         "requests": 1000, "errors": 10 if offset < 7 else 80, "p95_ms": 100, "cost_usd": 1})
        alert = worsening_service(rows)
        self.assertEqual(alert["service"], "search")
        self.assertGreater(alert["delta_pp"], 0)
