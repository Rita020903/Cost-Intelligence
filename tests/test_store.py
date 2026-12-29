"""SQLite contract tests. Tiny stand-ins isolate validation and query language behavior."""

from concurrent.futures import ThreadPoolExecutor
import json
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cost
from cost.store import Conflict, Missing, Store


def sample_rows():
    return [{"id": "A", "fee": 100, "fte": 1.0}, {"id": "B", "fee": None, "fte": 0.0}]


def review_rule(rows, payload, old):
    if payload.get("status") == "invalid":
        raise ValueError("复核不符合要求。")
    if old and "history" in old:
        raise AssertionError("Unexpected nested review history")
    return dict(
        key=payload["key"],
        status=payload["status"],
        note=payload["note"],
        prior=old["note"] if old else None,
        fee=rows[0]["fee"],
    )


def answer_rule(rows, question, context, reviews):
    if question == "invalid":
        raise ValueError("问题无效。")
    return dict(
        text=question,
        context={**context, "last": question},
        refs=[row["id"] for row in rows],
        reviews=len(reviews),
        clarification=False,
    )


class StoreTests(unittest.TestCase):
    def setUp(self):
        for key, module in {
            "data": SimpleNamespace(seeds=sample_rows, parse_csv=json.loads),
            "workflow": SimpleNamespace(validate=review_rule),
            "chat": SimpleNamespace(answer=answer_rule),
        }.items():
            substitute = patch.object(cost, key, module, create=True)
            substitute.start()
            self.addCleanup(substitute.stop)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        self.store = Store(self.folder)
        self.first = self.store.read()
        self.request = dict(epoch=1, name="新月份", csv='[{"id":"N","fee":55}]')
        self.review = dict(epoch=1, key="A:SPEND", rev=0, status="pending", note="待补充")
        self.ask = dict(epoch=1, thread="", turn=0, question="成本", context={"month": "2026-01"})

    def test_empty_remains_empty_until_import_and_can_be_restored(self):
        with TemporaryDirectory() as folder:
            blank = Store(folder, empty=True).read()
            self.assertFalse(blank["demo"])
            self.assertEqual(blank["rows"], [])
            reopened = Store(folder)
            self.assertEqual(reopened.read(), blank)
            result = reopened.import_data(self.request)
            self.assertFalse(result["duplicate"])
            self.assertEqual(len(reopened.read()["rows"]), 1)
            reopened.activate(dict(version=blank["version"], epoch=result["epoch"]))
            self.assertEqual(reopened.read()["rows"], [])
        self.assertEqual(Store(self.folder, empty=True).read(), self.first)

    def test_complete_snapshot_replaces_all_rows_and_preserves_old_versions(self):
        result = self.store.import_data(self.request)
        self.assertEqual(result, dict(epoch=2, version=2, count=1, duplicate=False))
        active = self.store.read()
        self.assertTrue(self.first["demo"])
        self.assertFalse(active["demo"])
        self.assertEqual([r["id"] for r in active["rows"]], ["N"])
        self.assertEqual([x["active"] for x in active["snapshots"]], [True, False])
        self.assertEqual([x["count"] for x in active["snapshots"]], [1, 2])
        self.assertEqual(self.store.activate(dict(version=2, epoch=2)), dict(version=2, epoch=2))
        self.assertEqual(self.store.activate(dict(version=1, epoch=2)), dict(version=1, epoch=3))
        restored = Store(self.folder).read()
        self.assertEqual(restored["rows"], self.first["rows"])
        self.assertTrue(restored["demo"])
        self.assertEqual(restored["snapshots"][1]["name"], self.first["name"])

    def test_content_identity_ignores_name_row_order_and_float_spelling(self):
        self.store.import_data(self.request)
        rows = list(reversed(sample_rows()))
        rows[0]["fte"] = 0
        repeat = self.store.import_data(dict(epoch=2, name="相同历史", csv=json.dumps(rows)))
        self.assertEqual(repeat, dict(duplicate=True, epoch=2, version=1, count=2))
        self.assertEqual(self.store.read()["version"], 2)
        duplicate = self.store.import_data(dict(self.request, epoch=2))
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(len(self.store.read()["snapshots"]), 2)
        rows[0]["fee"] = 0
        changed = self.store.import_data(dict(epoch=2, name="数值零", csv=json.dumps(rows)))
        self.assertFalse(changed["duplicate"])
        self.assertEqual(changed["version"], 3)

    def test_invalid_import_and_activation_leave_workspace_unchanged(self):
        for fields in (
            dict(csv=""),
            dict(csv="["),
            dict(csv="[]"),
            dict(name="  "),
            dict(epoch=True),
            dict(epoch=-1),
            dict(name="x" * 81),
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.store.import_data(dict(self.request, **fields))
        with self.assertRaises(Missing):
            self.store.activate(dict(version=7, epoch=1))
        for version in (True, 0, None, 2**80):
            with self.assertRaises(ValueError):
                self.store.activate(dict(version=version, epoch=1))
        self.assertEqual(self.store.read(), self.first)

    def test_review_journal_preserves_old_decisions_and_failed_writes(self):
        first = self.store.review(self.review)
        self.assertEqual(first["rev"], 1)
        self.assertTrue(first["at"])
        with self.assertRaises(Conflict):
            self.store.review(self.review)
        with self.assertRaises(ValueError):
            self.store.review(dict(self.review, rev=1, status="invalid"))
        self.assertEqual(self.store.read()["reviews"][self.review["key"]], first)
        second = self.store.review(dict(self.review, rev=1, note="已核实"))
        self.assertEqual(second["prior"], first["note"])
        self.assertEqual([n["rev"] for n in second["history"]], [1, 2])
        self.assertTrue(all("history" not in n for n in second["history"]))
        self.assertEqual([n["note"] for n in second["history"]], ["待补充", "已核实"])
        self.assertEqual(Store(self.folder).read()["reviews"][self.review["key"]], second)

    def test_stale_writes_rejected_across_switch_even_after_rollback(self):
        saved = self.store.review(self.review)
        chat = self.store.ask(self.ask)
        self.store.import_data(self.request)
        self.assertEqual(self.store.read()["reviews"], {})
        other = self.store.review(dict(self.review, epoch=2, note="另一账本"))
        self.assertNotEqual(other["fee"], saved["fee"])
        self.store.activate(dict(epoch=2, version=1))
        self.assertEqual(self.store.read()["reviews"], {self.review["key"]: saved})
        for method, payload in (
            (self.store.import_data, self.request),
            (self.store.activate, dict(epoch=1, version=2)),
            (self.store.review, dict(self.review, rev=1)),
            (self.store.ask, self.ask),
            (self.store.ask, dict(epoch=3, thread=chat["thread"], turn=1, question="上一月")),
        ):
            with self.assertRaises(Conflict):
                method(payload)
        with self.assertRaises(Missing):
            self.store.conversation(chat["thread"])
        self.assertEqual(self.store.read()["epoch"], 3)

    def test_followups_use_persisted_scope_but_read_current_reviews(self):
        one = self.store.ask(self.ask)
        self.assertEqual(one["turn"], 1)
        self.assertEqual(one["reply"]["reviews"], 0)
        other = self.store.ask(dict(self.ask, context={"month": "2026-08"}))
        self.assertNotEqual(other["thread"], one["thread"])
        self.store.review(self.review)
        followup = dict(
            self.ask, turn=1, thread=one["thread"], question="人力呢", context={"month": "1999-04"}
        )
        with self.assertRaises(ValueError):
            self.store.ask(dict(followup, question="invalid"))
        two = Store(self.folder).ask(followup)
        self.assertEqual(two["reply"]["context"]["month"], "2026-01")
        self.assertEqual(two["reply"]["reviews"], 1)
        with self.assertRaises(Conflict):
            self.store.ask(followup)
        convo = self.store.conversation(one["thread"])
        self.assertEqual(convo["turn"], 2)
        self.assertEqual([n["question"] for n in convo["turns"]], ["成本", "人力呢"])
        self.assertEqual(convo["turns"][1]["reply"], two["reply"])
        self.assertEqual(self.store.conversation(other["thread"])["turn"], 1)

    def test_counters_must_be_strict_and_conversations_are_scoped(self):
        for field in (
            dict(turn=True),
            dict(turn=1),
            dict(thread=None),
            dict(epoch=False),
            dict(question=" "),
            dict(context=[]),
            dict(question="甲" * 1001),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.store.ask(dict(self.ask, **field))
        for field in (dict(key=""), dict(rev=True), dict(epoch=1.0)):
            with self.assertRaises(ValueError):
                self.store.review(dict(self.review, **field))
        with self.assertRaises(Missing):
            self.store.conversation("unknown")

    def race(self, method, payload):
        gate = Barrier(2, timeout=8)

        def worker():
            gate.wait()
            try:
                method(payload)
            except Conflict:
                return "conflict"
            return "success"

        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = [pool.submit(worker) for _ in range(2)]
            self.assertCountEqual([f.result() for f in replies], ["success", "conflict"])

    def test_concurrent_review_commits_once(self):
        self.race(self.store.review, self.review)
        self.assertEqual(self.store.read()["reviews"][self.review["key"]]["rev"], 1)

    def test_concurrent_followup_commits_once(self):
        thread = self.store.ask(self.ask)["thread"]
        self.race(self.store.ask, dict(self.ask, thread=thread, turn=1, question="上月呢"))
        self.assertEqual(self.store.conversation(thread)["turn"], 2)

    def test_concurrent_snapshot_switch_commits_once(self):
        self.race(self.store.import_data, self.request)
        self.assertEqual(len(self.store.read()["snapshots"]), 2)
        self.assertEqual(self.store.read()["epoch"], 2)


if __name__ == "__main__":
    unittest.main()
