from unittest import TestCase
from cost import analytics, chat, data


class ReconciliationTests(TestCase):
    def setUp(self):
        self.rows = data.seeds()

    def test_net_equals_components(self):
        for month in analytics.options(self.rows)["month"]:
            for plan in analytics.PLANS:
                result = analytics.report(self.rows, dict(month=month, plan=plan))
                bridge = result["bridge"]
                current = result["current"]
                if current["gap"] is None:
                    self.assertIsNone(bridge)
                    self.assertIsNone(current["other_gap"])
                else:
                    self.assertEqual(current["gap"], current["other_gap"] + current["inside_gap"])
                    self.assertEqual(bridge["net"], current["gap"])
                    self.assertEqual(bridge["net"], bridge["leader"] + bridge["others"])
                    self.assertEqual(bridge["net"], bridge["over"] + bridge["under"])
        current = analytics.report(self.rows, {})["bridge"]
        self.assertEqual(current["others"], -670000)

    def test_budget_subcategories_require_evidence(self):
        for question in (
            "机器成本比 R2 高多少？",
            "10 月机器成本与年初预算相差多少？",
            "众测比计划高多少？",
            "BPO 超支了吗",
        ):
            answer = chat.answer(self.rows, question, {}, {})
            self.assertTrue(answer["clarification"], answer["text"])
            self.assertFalse(answer["refs"])

    def test_smallest_overspend(self):
        first = chat.answer(self.rows, "哪个项目超预算最少？", {}, {})
        self.assertEqual(first["context"]["winner"], "晨星配音")
        self.assertIn("$3,500.00", first["text"])
        self.assertEqual(
            chat.answer(self.rows, "为什么？", first["context"], {})["context"]["project"],
            "晨星配音",
        )
        largest = chat.answer(self.rows, "哪个项目超预算最多？", {}, {})
        self.assertIn("−$6,700.00", largest["text"])
        why = chat.answer(self.rows, "为什么？", largest["context"], {})
        self.assertIn("+$500.00", why["text"])
        self.assertIn("+$14,500.00", why["text"])
