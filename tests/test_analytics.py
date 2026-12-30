"""Report-level regression examples. Monetary expectations are in USD cents."""

from unittest import TestCase
from cost import analytics, data


class ReportingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = data.seeds()

    def test_full_month(self):
        result = analytics.report(self.rows, {})
        self.assertEqual(result["q"]["month"], "2026-10")
        self.assertTrue(result["comparable"])
        self.assertEqual(len(result["projects"]), 9)
        expected = dict(
            total=30890000,
            known=30890000,
            plan="r2",
            budget=30060000,
            gap=830000,
            remaining=-830000,
            external=16020000,
            billed=16055000,
            fee_gap=35000,
            matched_count=8,
            matched_gap=35000,
            cph=199600,
            cpc=42,
            output=729900,
            seconds=59.17,
        )
        self.assertEqual({k: result["current"][k] for k in expected}, expected)
        self.assertAlmostEqual(result["current"]["execution"], 308900 / 307900)
        self.assertEqual(
            {(v["project"], v["code"]) for v in result["alerts"]},
            {("海风字幕", "SPEND"), ("海风字幕", "CPH"), ("晨星配音", "LABOR"), ("晨星配音", "HC")},
        )

    def test_scoped_project_and_alert_identity(self):
        scope = dict(owner="小舟", line="内容本地化", vendor="青柚", language="英语")

        def signals(plan):
            report = analytics.report(self.rows, dict(scope, plan=plan))
            self.assertEqual([p["name"] for p in report["projects"]], ["海风字幕"])
            self.assertEqual(report["prior"]["total"], 5000000)
            return {s["code"]: s for s in report["alerts"]}

        latest = signals("auto")
        base = signals("base")
        self.assertEqual(latest["CPH"]["rate"], 0.2)
        self.assertEqual(latest["SPEND"]["rate"], 0.3)
        self.assertEqual(base["SPEND"]["rate"], 0.25)
        self.assertNotEqual(latest["SPEND"]["key"], base["SPEND"]["key"])
        self.assertEqual(latest["CPH"]["key"], base["CPH"]["key"])
        self.assertEqual(latest["SPEND"]["key"], signals("r2")["SPEND"]["key"])

    def test_invalid_query(self):
        for query in (
            [],
            {"project": "不存在"},
            {"owner": 1},
            {"plan": "random"},
            {"month": "2026-13"},
            {"month": False},
            {"month": []},
        ):
            with self.subTest(query=query), self.assertRaises(ValueError):
                analytics.normalize(self.rows, query)

    def test_empty_scope(self):
        report = analytics.report(self.rows, dict(line="视觉标注", language="法语"))
        self.assertFalse(report["comparable"])
        self.assertIsNone(report["current"]["known"])
        self.assertEqual(report["alerts"], [])
        self.assertEqual(report["projects"], [])

    def test_month_boundary_and_changed_scope(self):
        old, _, first, second = data.parse_csv(data.template())
        old.update(month="2025-12")
        first.update(month="2026-01")
        second.update(month="2026-01")
        r = analytics.report([old, first, second], {})
        self.assertEqual(r["prior"]["month"], "2025-12")
        self.assertFalse(r["comparable"])
        self.assertEqual([s["project"] for s in r["alerts"] if s["code"] == "CPH"], ["海风字幕"])
        second_result = next(p for p in r["projects"] if p["name"] == second["project"])
        self.assertIsNone(second_result["prior"]["hc"])

    def test_rolling_forecast_applies_to_whole_month(self):
        for month, expected in (("03", "base"), ("04", "r1"), ("07", "r1"), ("08", "r2")):
            result = analytics.report(self.rows, {"month": "2026-" + month})
            self.assertEqual(result["current"]["plan"], expected)
        scope = dict(project="麦田录音", month="2026-11")
        auto = analytics.report(self.rows, scope)["current"]
        self.assertEqual(auto["plan"], "r2")
        self.assertEqual(auto["missing_plan"], 1)
        self.assertIsNone(auto["budget"])
        self.assertIsNone(auto["gap"])
        self.assertIsNotNone(
            analytics.report(self.rows, dict(scope, plan="r1"))["current"]["budget"]
        )
        self.assertIsNone(
            analytics.report(self.rows, dict(month="2026-03", plan="r2"))["current"]["budget"]
        )

    def test_partial_month(self):
        nov = analytics.report(self.rows, {"month": "2026-11"})["current"]
        for key in ("missing", "missing_plan", "missing_billed"):
            self.assertEqual(nov[key], 1)
        for key in ("total", "budget", "billed", "gap", "remaining", "fee_gap", "cpc"):
            self.assertIsNone(nov[key])
        self.assertEqual(nov["known"], 28943000)
        self.assertEqual(nov["matched_count"], 7)
        self.assertEqual(nov["matched_gap"], 0)
        scoped = analytics.report(self.rows, dict(project="橙光听写", month="2026-11"))["current"]
        self.assertEqual(scoped["machine"], 0)
        self.assertIsNone(scoped["billed"])
        self.assertGreater(scoped["total"], 0)
        self.assertIsNone(scoped["matched_gap"])

    def test_shared_resources(self):
        shared = next(row for row in self.rows if row["id"] == "202610-S01")
        result = analytics.report([dict(shared, machine=5000000)], {})
        self.assertEqual(result["current"]["total"], 5000000)
        self.assertEqual(result["current"]["matched_count"], 0)
        for key in ("cpc", "cph", "seconds", "output"):
            self.assertIsNone(result["current"][key])
        self.assertEqual(result["alerts"], [])

    def test_unit_prices_and_weighted_time(self):
        a, b = data.parse_csv(data.template())[:2]
        a.update(output=2, seconds=25, bpo=201, fte=2)
        b.update(output=0, seconds=None, fte=0)

        def summary():
            return analytics.report([a, b], {})["current"]

        self.assertEqual(summary()["seconds"], 25)
        self.assertEqual(analytics.report([a], {})["current"]["cph"], 101)
        self.assertIsNone(analytics.report([b], {})["current"]["cph"])
        b.update(output=8, seconds=50)
        self.assertEqual(summary()["seconds"], 45)
        b.update(output=None)
        for key in ("seconds", "output", "cpc"):
            self.assertIsNone(summary()[key])

    def test_annual_matching(self):
        q = analytics.normalize(self.rows, dict(plan="r2"))
        grid = analytics.month_grid(self.rows, q)
        self.assertEqual(len(grid), 12)
        annual = analytics.annual(grid)
        self.assertEqual(annual["filled"], 10)
        self.assertEqual(annual["matched"], 3)
        self.assertEqual(annual["actual"], 269450400)
        self.assertEqual(annual["matched_cost"], sum(item["total"] for item in grid[7:10]))
        self.assertEqual(annual["gap"], sum(item["gap"] for item in grid[7:10]))
        short = analytics.annual(analytics.month_grid(data.parse_csv(data.template()), q))
        self.assertEqual(short["filled"], 2)
        self.assertIsNone(short["base"])
        self.assertEqual(short["recorded_base"], 19200000)


class RuleTests(TestCase):
    def setUp(self):
        self.old, _, self.row, _ = data.parse_csv(data.template())
        for item in (self.old, self.row):
            item.update(
                inside=10000, bpo=10000, crowd=0, machine=0, r2=20000, r2_inside=10000, hc=20, fte=1
            )

    def codes(self, **changes):
        result = analytics.report([self.old, dict(self.row, **changes)], {})
        return {s["code"] for s in result["alerts"]}

    def test_exact_and_below_threshold(self):
        self.assertEqual(self.codes(machine=2000), {"SPEND"})
        self.assertEqual(self.codes(machine=1999), set())
        self.assertEqual(self.codes(inside=8500), {"LABOR"})
        self.assertEqual(self.codes(inside=11500), {"LABOR"})
        self.assertEqual(self.codes(inside=8501), set())
        self.assertEqual(self.codes(bpo=11200), {"CPH"})
        self.assertEqual(self.codes(bpo=8800), {"CPH"})
        self.assertEqual(self.codes(bpo=11199), set())

    def test_headcount_requires_both_thresholds(self):
        self.assertEqual(self.codes(hc=17), {"HC"})
        self.assertEqual(self.codes(hc=23), {"HC"})
        self.old.update(hc=21)
        self.assertEqual(self.codes(hc=24), set())
        self.old.update(hc=5)
        self.assertEqual(self.codes(hc=7), set())

    def test_zero_reference_and_missing_prior(self):
        self.old.update(hc=0, bpo=0)
        self.assertEqual(self.codes(r2=0, r2_inside=0), {"UNPLANNED"})
        self.old.update(month="2026-08")
        self.assertEqual(self.codes(hc=30, bpo=11900), set())
