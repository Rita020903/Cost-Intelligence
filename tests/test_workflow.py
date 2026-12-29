"""Validation of real signals and the human attribution lifecycle."""

from unittest import TestCase

from cost import data, workflow


class WorkflowTests(TestCase):
    def setUp(self):
        self.rows = data.parse_csv(data.template())
        self.key = "202610-P01:SPEND:r2"
        self.payload = dict(
            key=self.key,
            code="SPEND",
            status="confirmed",
            tags=["需求增量", "班次调整"],
            note="已核对新增场次和实际排班",
            evidence="模拟工单 A-31 与排班表 B-02",
            amount=1500000,
            owner="小舟",
            action="下次直播前锁定加急工时",
            due="2026-11-15",
            followup="已按新排班复核并记录结果",
        )

    def validate(self, old=None, **changes):
        return workflow.validate(self.rows, {**self.payload, **changes}, old)

    def test_confirm_act_close_reopen(self):
        confirmed = self.validate()
        active = self.validate(confirmed, status="active")
        closed = self.validate(active, status="closed")
        reopened = self.validate(closed, status="pending", note=" 新增调价单待复核 ")
        self.assertEqual(reopened["status"], "pending")
        self.assertEqual(reopened["note"], "新增调价单待复核")
        self.assertEqual(
            [x["status"] for x in (confirmed, active, closed)], ["confirmed", "active", "closed"]
        )

    def test_data_correction_and_exclusion(self):
        payload = dict(key=self.key, status="data", note="账期需更正")
        bad_data = workflow.validate(self.rows, payload, None)
        excluded = workflow.validate(self.rows, dict(payload, status="excluded"), bad_data)
        self.assertEqual(excluded["tags"], [])
        self.assertIsNone(excluded["amount"])
        with self.assertRaises(ValueError):
            self.validate(excluded, status="confirmed")
        self.assertEqual(self.validate(excluded, status="pending")["status"], "pending")

    def test_disallowed_shortcuts(self):
        for start, end in (
            (None, "active"),
            (None, "closed"),
            ("confirmed", "closed"),
            ("closed", "active"),
            ("data", "closed"),
        ):
            with self.subTest(start=start, end=end), self.assertRaisesRegex(ValueError, "状态"):
                self.validate({"status": start} if start else None, status=end)

    def test_required_fields_at_each_step(self):
        cases = (
            (None, "confirmed", ("note", "tags", "evidence")),
            ("confirmed", "active", ("evidence", "owner", "due", "action")),
            ("active", "closed", ("tags", "followup", "action", "evidence")),
        )
        for old, status, fields in cases:
            for field in fields:
                with self.subTest(status=status, field=field), self.assertRaises(ValueError):
                    self.validate(
                        {"status": old} if old else None,
                        status=status,
                        **{field: [] if field == "tags" else "   "},
                    )

    def test_invalid_values(self):
        bad = {
            "tags": ("需求增量", ["未知标签"], ["需求增量"] * 2, [{}]),
            "amount": (True, 2.5, "500", -(10**12) - 1, 10**12 + 1),
            "due": ("2026-02-29", "2026-1-2", "20260102", "明天"),
            "owner": ("名" * 61,),
            "note": (None, "\x00", "记" * 801),
            "evidence": (["附件"],),
        }
        for field, values in bad.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    self.validate(**{field: value})
        self.assertEqual(self.validate(amount=-12345)["amount"], -12345)

    def test_signal_recomputed_from_ledger(self):
        for changes in (
            dict(key=""),
            dict(code="LABOR"),
            dict(key="other:SPEND:r2"),
            dict(key="202609-P01:SPEND:r2"),
            dict(key="202610-P01:SPEND:mom"),
            dict(key="202610-P01:CPH:r2", code="CPH"),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.validate(**changes)
        # Keep the same row id but remove the overspend from the ledger.
        next(r for r in self.rows if r["id"] == "202610-P01")["bpo"] = 2000000
        with self.assertRaises(ValueError):
            self.validate(value=6500000, reference=5000000)

    def test_persist_only_review_fields(self):
        foreign = dict(rev=900, at="2001-01-01", history=[{}], value=1, project="别的项目", rate=99)
        saved = self.validate(**foreign)
        self.assertEqual(saved, self.payload)
        self.assertFalse(set(saved).intersection(foreign))
