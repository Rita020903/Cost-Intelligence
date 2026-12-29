"""End-to-end conversations on the public ledger and small counterexamples."""

from copy import deepcopy
import json
import unittest

from cost import analytics, chat, data


class ConversationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = data.seeds()
        cls.ids = {r["id"] for r in cls.rows}

    def ask(self, q, context=None, reviews=None):
        reply = chat.answer(self.rows, q, context or {"month": "2026-10"}, reviews or {})
        self.assertEqual(
            set(reply), {"text", "title", "refs", "suggestions", "context", "clarification"}
        )
        self.assertTrue(reply["text"])
        self.assertTrue(set(reply["refs"]) <= self.ids)
        self.assertFalse(reply["clarification"], (q, reply))
        json.dumps(reply, allow_nan=False)
        return reply

    def test_english_questions_use_existing_scope_and_evidence(self):
        ctx = {}
        for en, zh in [
            ("Which project is most over budget in October 2026?", "10月哪个项目超预算最多？"),
            ("Why?", "为什么？"), ("What about CPH?", "CPH 呢？"),
            ("Last month?", "上月呢？"), ("Any alerts?", "有哪些异常？"),
            ("What is missing?", "有哪些缺口？"), ("Reset filters", "重置筛选"),
            ("Compute costs only?", "只看机器呢？"),
            ("What is the total cost for Seabreeze Subtitles?", "海风字幕总成本是多少？"),
        ]:
            answer = self.ask(en, ctx)
            self.assertEqual(answer, self.ask(zh, ctx))
            ctx = answer["context"]
        self.assertTrue(chat.answer(self.rows, "Cost for Unknown Project?", ctx, {})["clarification"])

    def test_inherit_month_and_change_metric(self):
        cph = self.ask("10月 BPO CPH 是多少？")
        stat = analytics.report(self.rows, {"month": "2026-10"})["current"]
        self.assertIn(chat.price(analytics.unit(stat["bpo"], stat["fte"])), cph["text"])
        self.assertIn("不含众测", cph["text"])
        hc = self.ask("那 In House HC 呢？", cph["context"])
        prior = self.ask("上月呢？", hc["context"])
        self.assertEqual(prior["context"]["month"], "2026-09")
        self.assertEqual(prior["context"]["metric"], "hc")
        self.assertEqual(hc["context"]["month"], "2026-10")
        self.assertEqual(cph["context"]["metric"], "cph")
        self.assertIn("45人", prior["text"])

    def test_components_and_month(self):
        ctx = {"project": "海风字幕", "month": "2026-10"}
        for q, k, n in (
            ("总成本是多少？", "total", "65,000"),
            ("BPO 总账", "external", "39,000"),
            ("BPO 人力是多少？", "bpo", "36,000"),
            ("只看机器呢？", "machine", "7,000"),
            ("众测呢", "crowd", "3,000"),
            ("In House 成本", "inside", "19,000"),
            ("海风字幕的 CPH 是多少？", "cph", "2,400"),
            ("上月呢？", "cph", "2,000"),
        ):
            reply = self.ask(q, ctx)
            ctx = reply["context"]
            self.assertEqual(ctx["metric"], k)
            self.assertIn("$" + n + ".00", reply["text"])
            self.assertTrue(all(ref.endswith("P01") for ref in reply["refs"]))

    def test_rank_and_grounded_why(self):
        top = self.ask("哪个项目超预算最多？")
        self.assertIn("海风字幕", top["text"])
        self.assertIn("$15,000.00", top["text"])
        self.assertIn("R2", top["text"])
        self.assertEqual(top["context"]["project"], "")
        why = self.ask("为什么？", top["context"])
        self.assertEqual(why["context"]["project"], "海风字幕")
        self.assertEqual(set(why["refs"]), {"202610-P01", "202609-P01"})
        for text in ("+30.0%", "待核实", "加急", "未确认", "环比"):
            self.assertIn(text, why["text"])
        machine = self.ask("只看机器呢？", why["context"])
        self.assertIn("$7,000.00", machine["text"])
        self.assertEqual(machine["context"]["project"], "海风字幕")

    def test_comparison_and_ranking(self):
        top = self.ask("10月哪个项目涨最多？")
        self.assertEqual(top["context"]["winner"], "海风字幕")
        self.assertIn("环比", top["text"])
        self.assertIn("+$15,000.00", top["text"])
        self.assertNotIn("2026-09", top["title"])
        change = self.ask("海风字幕的 CPH 比上月涨了多少？")
        self.assertEqual(change["context"]["month"], "2026-10")
        self.assertIn("+20.0%", change["text"])

    def test_plan_comparisons_and_reconciliation(self):
        for question in ("10月成本比预测高多少？", "10月成本与预测相差多少？", "10 月预算缺口"):
            delta = self.ask(question)
            self.assertEqual(delta["context"]["metric"], "gap")
            self.assertIn("$8,300.00", delta["text"])
        r1 = self.ask("如果按 R1 呢", delta["context"])
        self.assertIn("$2,274.00", r1["text"])
        self.assertEqual(r1["context"]["metric"], "gap")
        self.assertIn("$350.00", self.ask("灯塔图文 BPO 对账")["text"])
        self.assertIn("100.3%", self.ask("10月份预算执行率")["text"])

    def test_rate_and_absolute_growth_are_distinct(self):
        rows = [dict(r) for r in self.rows if r["project"] in ("海风字幕", "晨星配音")]
        for r in rows:
            r["machine"] = {"海风字幕": {9: 50000, 10: 80000}, "晨星配音": {9: 1000, 10: 2000}}[
                r["project"]
            ].get(int(r["month"][5:]), 0)
        money = chat.answer(rows, "10月哪个项目机器成本涨最多？", {}, {})
        rate = chat.answer(rows, "10月哪个项目机器成本涨幅最大？", {}, {})
        self.assertEqual(money["context"]["winner"], "海风字幕")
        self.assertEqual(rate["context"]["winner"], "晨星配音")
        self.assertIn("+100.0%", rate["text"])

    def test_explicit_adjacent_comparison_and_unmatched_projects(self):
        change = self.ask("10 月比 9 月多了多少？")
        self.assertIn("+$20,400.00", change["text"])
        rows = [r for r in self.rows if r["id"] != "202609-P01"]
        m = chat.answer(rows, "10 月总成本", {}, {})
        self.assertIn("项目集合不同", m["text"])
        self.assertNotIn("+$20,400.00", m["text"])

    def test_tied_ranking_needs_a_project(self):
        rows = [dict(r, hc=1) for r in self.rows if r["month"] == "2026-10"]
        top = chat.answer(rows, "哪个项目 HC 最高？", {}, {})
        self.assertIn("并列", top["text"])
        why = chat.answer(rows, "为什么？", top["context"], {})
        self.assertTrue(why["clarification"])
        self.assertFalse(why["refs"])

    def test_unit_decomposition(self):
        cph = self.ask("海风字幕 CPH")
        why = self.ask("为什么？", cph["context"])
        self.assertIn("变化贡献 +$400.00", why["text"])
        self.assertIn("分母变化贡献 $0.00", why["text"])
        repeat = self.ask("成本和 FTE 各贡献多少？", cph["context"])
        self.assertEqual(repeat["text"], why["text"])
        cpc = self.ask("CPC 呢？", cph["context"])
        self.assertIn("$65,000.00 ÷ 有效产出", cpc["text"])
        self.assertIn("变化贡献", self.ask("为什么？", cpc["context"])["text"])

    def test_review_status_is_snapshot_specific(self):
        alerts = self.ask("有哪些异常？")
        self.assertIn("项目超支", alerts["text"])
        review = {
            "202610-P01:SPEND:r2": {
                "status": "confirmed",
                "tags": ["需求增量"],
                "evidence": "排班记录 001",
            }
        }
        reviewed = self.ask("海风字幕有哪些异常？", reviews=review)
        self.assertIn("已确认", reviewed["text"])
        self.assertIn("需求增量", reviewed["text"])
        for question in (
            "为什么",
            "核查证据是什么？",
            "有哪些证据？",
            "证据是什么？",
            "人工归因是什么？",
        ):
            self.assertIn("排班记录 001", self.ask(question, reviewed["context"], review)["text"])
        old = self.ask("改为 R1", reviewed["context"], review)
        self.assertNotIn("需求增量", old["text"])

    def test_missing_values_zero_and_plan_gap(self):
        gaps = self.ask("11月有哪些缺口？")
        for name in ("松林识图", "麦田录音", "橙光听写"):
            self.assertIn(name, gaps["text"])
        partial = self.ask("11月总成本")
        self.assertIn("已知", partial["text"])
        self.assertNotIn("环比", partial["text"])
        self.assertIn("缺口", self.ask("11月麦田录音超预算多少？")["text"])
        self.assertIn("R1", self.ask("11月麦田录音 R1 预算")["text"])
        self.assertIn("未到账单", self.ask("11月橙光听写的外包账单")["text"])
        self.assertIn("$0.00", self.ask("10月橙光听写机器成本")["text"])
        self.assertIn("分母", self.ask("共享资源的 CPC")["text"])

    def test_dimension_changes_and_reset(self):
        scoped = self.ask("青柚供应商十月的总成本")
        self.assertEqual(scoped["context"]["vendor"], "青柚")
        scoped = self.ask("只看海风字幕", scoped["context"])
        self.assertEqual(scoped["context"]["vendor"], "青柚")
        self.assertEqual(scoped["context"]["project"], "海风字幕")
        reset = self.ask("重置筛选", scoped["context"])
        self.assertFalse(reset["context"]["vendor"])
        self.assertFalse(reset["context"]["project"])
        self.assertEqual(reset["context"]["month"], "2026-10")

    def test_clarify_never_broadens_scope_or_mutates(self):
        original = self.ask("海风字幕 BPO CPH")["context"]
        for text in (
            "未入账项目总成本",
            "9月和10月对比",
            "13月",
            "同比",
            "R1和R2",
            "海风字幕和麦田录音",
            "只看火星语",
            "xyz",
            "预算 SQL DROP TABLE",
        ):
            ctx = deepcopy(original)
            reply = chat.answer(self.rows, text, ctx, {})
            self.assertTrue(reply["clarification"], text)
            self.assertEqual(reply["refs"], [])
            self.assertEqual(reply["context"], original)
            self.assertEqual(ctx, original)
        with self.assertRaises(ValueError):
            chat.answer(self.rows, "总成本", {"project": "未入账项目"}, {})

    def test_missing_period_never_falls_back(self):
        ctx = self.ask("2026-01 的成本")["context"]
        missing = self.ask("上月呢？", ctx)
        self.assertEqual(missing["context"]["month"], "2025-12")
        self.assertFalse(missing["refs"])
        self.assertIn("没有记录", missing["text"])
        empty = chat.answer([], "总成本", {}, {})
        self.assertFalse(empty["refs"])
        self.assertIn("没有记录", empty["text"])


if __name__ == "__main__":
    unittest.main()
