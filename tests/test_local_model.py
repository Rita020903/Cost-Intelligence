import copy
import json
from pathlib import Path
import tempfile
import unittest

from demo.build import build
from evaluate_model import check, grade, REPORT, run, SYSTEM
from study_cases import fixtures


class OfflineStudy(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(REPORT.read_text(encoding="utf-8"))

    def test_transcript_and_totals(self):
        summary = check(self.report)
        self.assertEqual(summary["primary"], dict(total=40, passed=5, invalid=10))
        self.assertEqual(summary["followups"], dict(total=12, passed=2, invalid=0))
        self.assertEqual(summary["controls"], dict(total=12, passed=3, invalid=3))
        self.assertEqual(summary["paired"]["control_only"], ["H12", "H16"])
        self.assertEqual(summary["threads"], dict(total=4, passed=0))

    def test_changes_caught_without_inference(self):
        for field, value in (("expected", "123"), ("input", ""), ("passed", True),
                             ("history", []), ("status", "correct")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                changed = copy.deepcopy(self.report)
                changed["cases"][-1][field] = value
                check(changed)
        self.report["cases"][-1]["control"]["output"] = "UNKNOWN"
        with self.assertRaises(ValueError):
            check(self.report)

    def test_scoring_requires_one_answer(self):
        for raw, target in ((" −2,500.00 USD ", "-2500"), ("$2,400", "2400"),
                            ("P03， P01", "P01,P03"), ("零", "0"), ("0", "UNKNOWN"),
                            ("P01,P01", "P01"), ("1,00", "100"), ("2600", "2400"),
                            ("202611-P05 松林识图", "P05"), ("=300", "300")):
            with self.subTest(raw=raw):
                self.assertEqual(grade(raw, target)["passed"], raw in {" −2,500.00 USD ", "$2,400", "P03， P01"})
        self.assertEqual(grade("CLARIFY", "UNKNOWN")["status"], "wrong")
        self.assertEqual(grade("CPH=2400", "2400")["status"], "invalid")

    def test_no_labels_in_chat_and_no_control_leakage(self):
        chats = []
        def stub(chat):
            chats.append(chat)
            return f"raw {len(chats)}", 0
        run(stub)
        self.assertEqual(len(chats), 52)
        thread = []
        for r in fixtures():
            if not r["control"]:
                thread = []
            header = {"role": "system", "content": SYSTEM + r["input"]}
            user = {"role": "user", "content": r["question"]}
            self.assertEqual(chats.pop(0), [header, *thread, user])
            thread.extend([user, {"role": "assistant", "content": f"raw {52-len(chats)}"}])
            if r["control"]:
                self.assertEqual(chats.pop(0), [header, {"role": "user", "content": r["control"]["question"]}])
        self.assertFalse(chats)

    def test_numerical_references_against_ledger_and_edge_cases(self):
        ref = {r["id"]: r["expected"] for r in fixtures()}
        self.assertEqual(len(ref), 40)
        self.assertEqual(int(ref["C01"]), 36000 + 19000 + 7000 + 3000)
        self.assertEqual(int(ref["C04"]), (36000 + 19200) / (15 + 10))
        self.assertEqual(int(ref["A02"]) + 15000, int(ref["C02"]))
        self.assertEqual(int(ref["A03"]) + int(ref["A04"]), 15000)
        self.assertEqual((ref["C06"], ref["C07"], ref["H14"]), ("0", "UNKNOWN", "CLARIFY"))
        self.assertEqual((ref["H02"], ref["H11"], ref["H16"]), ("2100", "2000", "18100"))

    def test_static_bundle_includes_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            build(target)
            for name in ("study.html", "study.js", "study.css", REPORT.name):
                self.assertEqual((target / "docs" / name).read_bytes(), (REPORT.parent / name).read_bytes())
