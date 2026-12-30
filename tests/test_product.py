"""Application regressions. No model, network, or external ledger required."""
import csv
import io
import json
from tempfile import TemporaryDirectory
from unittest import TestCase

import evaluate_product
from cost import analytics, chat, data, service, workflow
from cost.store import Store


class ProductTests(TestCase):
    def setUp(self):
        self.rows = data.seeds()
        self.query = {"month": "2026-10", "plan": "r2"}
        self.kept = [r for r in self.rows if r["id"] != "202610-P01"]
        self.sea = next(r for r in self.rows if r["id"] == "202610-P01")

    def test_bilingual_replay(self):
        cases = evaluate_product.run()
        old = json.loads(evaluate_product.BASELINE.read_text(encoding="utf-8"))
        self.assertEqual(sum(r["passed"] for r in old), 7)
        self.assertEqual(len(cases), 16)
        self.assertEqual(evaluate_product.spec(old), evaluate_product.spec(cases))
        for case in cases:
            self.assertTrue(case["passed"], case)

    def test_pending_metric_survives_time_changes(self):
        ctx = self.query
        for question in ["10月超支的项目有哪些？", "它的 CPH 呢？", "上月呢？"]:
            reply = chat.answer(self.rows, question, ctx, {})
            ctx = reply["context"]
        self.assertTrue(reply["clarification"])
        self.assertIn("海风字幕", reply["suggestions"])
        self.assertFalse(reply["refs"])
        resolved = chat.answer(self.rows, "海风字幕", ctx, {})
        self.assertIn("$2,000.00", resolved["text"])
        self.assertEqual(resolved["refs"][0], "202609-P01")
        self.assertFalse(resolved["context"].get("pending_project"))
        changed = chat.answer(self.rows, "海风字幕的机器费", ctx, {})
        self.assertIn("$2,100.00", changed["text"])
        all_projects = chat.answer(self.rows, "全部项目的 CPH 呢？", ctx, {})
        self.assertEqual(all_projects["context"]["project"], "")
        self.assertFalse(all_projects["clarification"])

    def test_omission_consistent_across_surfaces(self):
        with TemporaryDirectory() as path:
            state = Store(path).read()
        demo = service.view(state, self.query)
        self.assertEqual(demo["omission"], dict(name="海风字幕", row="202610-P01",
                         received=8, expected=9, known=24390000, held=True, apparent=-670000))
        self.assertEqual(demo["bridge"]["net"], 830000)
        self.assertEqual(demo["zero_probe"]["value"], 6500000)
        self.assertIsNone(demo["zero_probe"]["rate"])
        self.assertEqual(len(state["rows"]), 108)
        state.update(rows=self.kept, demo=False)
        view = service.view(state, self.query)
        self.assertNotIn("omission", view)
        self.assertIsNone(view["current"]["total"])
        self.assertIsNone(view["bridge"])
        self.assertIsNone(view["annual"]["base"])
        self.assertEqual(view["annual"]["matched"], demo["annual"]["matched"] - 1)
        self.assertIsNone(view["grid"][9]["gap"])
        export = service.export_csv(state, dict(self.query, kind="summary"))
        october = list(csv.DictReader(io.StringIO(export)))[9]
        self.assertEqual(october["gap"], "")
        self.assertEqual(october["missing_rows"], "海风字幕")
        self.assertEqual(october["coverage_basis"], "previous")
        answer = chat.answer(self.kept, "超预算多少？", self.query, {})
        self.assertIn("8/9", answer["text"])
        self.assertNotIn("6,700", answer["text"])
        self.assertIn("202609-P01", answer["refs"])
        self.assertEqual(analytics.report(self.kept, dict(self.query, project="晨星配音"))
                         ["current"]["gap"], 350000)

    def test_roster_can_confirm_an_exit(self):
        subset = [r["project"] for r in self.kept if r["month"] == "2026-10"]
        manifest = {"2026-10": subset}
        self.assertEqual(analytics.report(self.kept, self.query, manifest)["current"]["gap"], -670000)
        manifest["2026-10"].append("未出现过的新项目")
        self.assertIsNone(analytics.report(self.kept, self.query, manifest)["current"]["gap"])
        with self.assertRaises(ValueError):
            data.parse_roster("month,project\n2026-10,海风字幕\n", self.rows)
        with self.assertRaises(ValueError):
            data.parse_roster("month,project\n2026-10,A\n2026-10,A\n", [])

    def test_roster_tracks_snapshot_identity(self):
        roster = "month,project\n2026-10,海风字幕\n2026-10,新项目\n"
        with TemporaryDirectory() as path:
            store = Store(path)
            payload = dict(name="A", csv=data.csv_text([self.sea]), epoch=store.read()["epoch"])
            first = store.import_data(dict(payload, roster=roster))
            second = store.import_data(dict(payload, epoch=first["epoch"]))
            self.assertNotEqual(first["version"], second["version"])
            self.assertFalse(store.read()["roster"])
            store.activate(dict(version=first["version"], epoch=second["epoch"]))
            state = store.read()
            text = service.export_csv(state, {"kind": "roster"})
            self.assertEqual(data.parse_roster(text, [self.sea]), state["roster"])
            self.assertEqual(service.view(state, self.query)["current"]["missing_rows"], ["新项目"])

    def test_zero_plan_is_an_amount_only_signal(self):
        rows = [dict(self.sea, r2=0, r2_inside=0, machine=None)]
        report = analytics.report(rows, self.query)
        alert, = report["alerts"]
        self.assertEqual(alert["code"], "UNPLANNED")
        self.assertIsNone(alert["rate"])
        self.assertEqual(alert["delta"], 5800000)
        self.assertIsNone(report["current"]["total"])
        self.assertIn("零基准", chat.answer(rows, "有哪些异常？", self.query, {})["text"])
        workflow.validate(rows, dict(key=alert["key"], status="pending", note="核对已知支出"), None)
