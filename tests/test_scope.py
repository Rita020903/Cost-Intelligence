"""Regression set for ranked references, explicit scope changes and paraphrases."""
import unittest

from cost import chat, data


class FollowupScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = data.seeds()

    def run_questions(self, *questions):
        ctx = {"month": "2026-10"}
        for question in questions:
            result = chat.answer(self.rows, question, ctx, {})
            ctx = result["context"]
        return result

    def test_rank_to_unit_price_direct_or_via_why(self):
        for first, why, last in [
            ("哪个项目超预算最多？", "为什么？", "它的CPH呢？"),
            ("Which project is most over budget?", "Why?", "What's its CPH?"),
        ]:
            with self.subTest(first=first):
                direct = self.run_questions(first, last)
                self.assertEqual(direct, self.run_questions(first, why, last))
                self.assertEqual(direct["context"]["project"], "海风字幕")
                self.assertEqual(direct["refs"], ["202610-P01", "202609-P01"])
                self.assertIn("$2,400.00", direct["text"])

    def test_list_order_is_immaterial(self):
        for question in (
            "10月哪些项目超预算？", "10月超预算的项目有哪些？", "请列出十月超支的项目",
            "Which projects were over budget in October?", "List projects over budget in October.",
        ):
            with self.subTest(question=question):
                answer = self.run_questions(question)
                self.assertFalse(answer["clarification"])
                self.assertEqual(answer["context"]["intent"], "ranking")
                self.assertIn("海风字幕", answer["text"])
                self.assertIn("晨星配音", answer["text"])
        self.assertEqual(self.run_questions("10月超预算多少？")["context"]["intent"], "value")

    def test_unresolved_pronoun_cannot_return_a_global_value(self):
        for first in ([], ["10月总成本"], ["10月超预算的项目有哪些？"]):
            with self.subTest(first=first):
                reply = self.run_questions(*first, "它的 CPH 呢？")
                self.assertTrue(reply["clarification"])
                self.assertEqual(reply["refs"], [])
        tied = [dict(r, hc=1) for r in self.rows if r["month"] == "2026-10"]
        rank = chat.answer(tied, "哪个项目 HC 最高？", {}, {})
        reply = chat.answer(tied, "What is its CPH?", rank["context"], {})
        self.assertTrue(reply["clarification"])
        self.assertEqual(reply["refs"], [])

    def test_named_project_reset_and_month_are_respected(self):
        top = "哪个项目超预算最多？"
        self.assertIn("$2,000.00", self.run_questions(top, "这个项目上月的CPH？")["text"])
        self.assertEqual(self.run_questions(top, "晨星配音的 CPH？")["context"]["project"], "晨星配音")
        self.assertIn("$1,996.00", self.run_questions(top, "它的CPH呢？", "全部项目呢？")["text"])
        self.assertIn("$1,996.00", self.run_questions(top, "CPH for all projects?")["text"])
        self.assertEqual(self.run_questions(top, "上月呢？")["context"]["intent"], "ranking")
        self.assertEqual(self.run_questions(top, "上月呢？")["context"]["month"], "2026-09")

    def test_project_list_has_no_top_three_truncation(self):
        rows = [dict(r, r2=0) for r in self.rows if r["month"] == "2026-10"]
        answer = chat.answer(rows, "10月超预算的项目有哪些？", {}, {})
        self.assertTrue(all(row["project"] in answer["text"] for row in rows))
