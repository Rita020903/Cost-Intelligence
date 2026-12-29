"""Loopback integration tests with an isolated database and an ephemeral port."""

import csv
from http.client import HTTPConnection
from io import StringIO
import json
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib.parse import urlencode

from cost import data
from cost.server import Server


class HttpTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        server = Server(0, tmp.name)
        self.addCleanup(server.server_close)
        self.address = server.server_address
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        self.initial = self.get("view")
        self.epoch = self.initial["epoch"]
        self.key = "202610-P01:SPEND:r2"
        self.review = dict(
            epoch=self.epoch,
            rev=0,
            key=self.key,
            status="confirmed",
            note="场次数量已与排班表核对",
            evidence="模拟排班单 D-18",
            tags=["需求增量"],
            amount=1500000,
        )

    def request(self, method, path, status=200, body=None, headers=None):
        conn = HTTPConnection(*self.address, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, status, (path, raw[:300]))
            self.assertEqual(int(response.headers["Content-Length"]), len(raw))
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            if response.headers.get_content_type() == "application/json":
                value = json.loads(raw)
                if status >= 400:
                    self.assertTrue(value["error"])
                return value
            return response.headers, raw
        finally:
            conn.close()

    def get(self, resource, status=200, **query):
        return self.request(
            "GET", "/api/" + resource + ("?" + urlencode(query) if query else ""), status
        )

    def post(self, resource, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return self.request(
            "POST",
            "/api/" + resource,
            status,
            body,
            {"Content-Type": "application/json", "X-Cost": "1"},
        )

    def download(self, kind, **query):
        headers, body = self.get("export", kind=kind, epoch=self.epoch, **query)
        self.assertEqual(headers.get_content_type(), "text/csv")
        self.assertIn(f"cost-{kind}.csv", headers["Content-Disposition"])
        self.assertTrue(body.startswith(b"\xef\xbb\xbf"))
        return body.decode("utf-8-sig")

    def ask(self, question, previous=None, **extra):
        payload = dict(epoch=self.epoch, turn=0, question=question, **extra)
        if previous:
            payload.update(turn=previous["turn"], thread=previous["thread"])
        return self.post("ask", payload)

    def test_page_dashboard_and_budget(self):
        headers, body = self.request("GET", "/")
        self.assertEqual(headers.get_content_type(), "text/html")
        self.assertIn(b"app.js", body)
        self.assertTrue(self.initial["demo"])
        self.assertEqual(self.initial["current"]["month"], "2026-10")
        self.assertEqual(self.initial["current"]["gap"], 830000)
        self.assertEqual(self.initial["annual"]["filled"], 10)
        for plan, expected in (("base", 5200000), ("r1", 5100000), ("r2", 5000000)):
            view = self.get("view", project="海风字幕", plan=plan)
            self.assertEqual(view["current"]["budget"], expected)
            self.assertEqual(view["current"]["total"], 6500000)
            self.assertEqual(view["grid"][9]["gap"], 6500000 - expected)
        self.get("view", 400, plan="unknown")
        self.get("records", 400, ids="202610-P01,no-such-row")
        self.get("export", 400, kind="unknown")

    def test_followup_review_and_evidence(self):
        top = self.ask("哪个项目超预算最多？", context=self.initial["q"])
        self.assertIn("海风字幕", top["reply"]["text"])
        # A continuation must use the stored scope even if a client sends another one.
        why = self.ask("为什么？", top, context={"project": "晨星配音", "month": "2026-05"})
        self.assertEqual(why["reply"]["context"]["project"], "海风字幕")
        self.assertIn("待核实", why["reply"]["text"])
        records = self.get("records", ids=",".join(why["reply"]["refs"]), epoch=self.epoch)
        self.assertEqual({r["id"] for r in records}, {"202609-P01", "202610-P01"})
        self.post(
            "ask",
            dict(thread=top["thread"], turn=top["turn"], epoch=self.epoch, question="上月呢？"),
            409,
        )
        self.post("review", dict(self.review, evidence=""), 400)
        saved = self.post("review", self.review)
        self.assertEqual(saved["rev"], 1)
        self.post("review", self.review, 409)
        checked = self.ask("有哪些证据？", why)
        self.assertIn("已确认", checked["reply"]["text"])
        self.assertIn(self.review["evidence"], checked["reply"]["text"])
        doing = dict(
            self.review, status="active", rev=1, owner="小舟", action="复核排班单", due="2026-11-10"
        )
        self.post("review", doing)
        self.post("review", dict(doing, status="closed", rev=2), 400)
        self.post("review", dict(doing, status="closed", rev=2, followup="排班已复核"))
        final = self.get("view", epoch=self.epoch)
        alert = next(item for item in final["alerts"] if item["key"] == self.key)
        self.assertEqual(alert["status"], "closed")
        self.assertEqual(
            [r["status"] for r in alert["review"]["history"]], ["confirmed", "active", "closed"]
        )
        thread = self.get("thread", thread=top["thread"])
        self.assertEqual(thread["turn"], 3)
        self.assertEqual(thread["turns"][1]["reply"], why["reply"])
        self.assertEqual(thread["turns"][-1]["reply"], checked["reply"])

    def test_recompute_signal_and_ignore_forged_metadata(self):
        self.post("review", dict(self.review, key="202609-P01:SPEND:r2", value=9999999), 400)
        self.post("review", dict(self.review, status="closed", history=[{"status": "active"}]), 400)
        fake = dict(value=42, reference=42, at="2000-01-01", history=[{"rev": 60}])
        saved = self.post("review", dict(self.review, **fake))
        self.assertNotEqual(saved["at"], fake["at"])
        self.assertEqual(saved["history"][0]["rev"], 1)
        signal = next(s for s in self.get("view")["alerts"] if s["key"] == self.key)
        self.assertEqual(signal["value"], 6500000)
        self.assertEqual(signal["reference"], 5000000)
        self.assertNotIn("value", signal["review"])

    def test_snapshot_change_and_stale_operations(self):
        old = self.ask("总成本是多少？")
        self.post("review", self.review)
        payload = dict(epoch=self.epoch, name="双月样例", csv=self.download("template"))
        self.post("import", dict(payload, csv="无效表头"), 400)
        self.assertEqual(self.get("view")["epoch"], self.epoch)
        changed = self.post("import", payload)
        self.assertEqual(changed["count"], 4)
        self.assertGreater(changed["epoch"], self.epoch)
        self.assertTrue(self.post("import", dict(payload, epoch=changed["epoch"]))["duplicate"])
        self.assertTrue(all(s["review"] is None for s in self.get("view")["alerts"]))
        self.get("records", 409, ids="202610-P01", epoch=self.epoch)
        self.get("export", 409, kind="source", epoch=self.epoch)
        self.get("view", 409, epoch=self.epoch)
        self.post("review", self.review, 409)
        self.post("import", payload, 409)
        self.post("activate", dict(epoch=self.epoch, version=self.initial["version"]), 409)
        self.get("thread", 404, thread=old["thread"])
        restored = self.post(
            "activate", dict(epoch=changed["epoch"], version=self.initial["version"])
        )
        result = self.get("view", epoch=restored["epoch"])
        self.assertEqual(
            next(s for s in result["alerts"] if s["key"] == self.key)["status"], "confirmed"
        )
        self.post(
            "ask",
            dict(epoch=restored["epoch"], thread=old["thread"], turn=1, question="为什么？"),
            409,
        )

    def test_csv_scope_units_missing_values_and_notes(self):
        source = self.download("source", project="海风字幕")
        self.assertEqual(data.parse_csv(source), data.seeds())
        ledger = data.parse_csv(self.download("ledger", project="海风字幕"))
        self.assertEqual([r["id"] for r in ledger], ["202610-P01"])
        summary = list(csv.DictReader(StringIO(self.download("summary"))))
        self.assertEqual(len(summary), 12)
        self.assertEqual(summary[9]["total"], "308900.00")
        self.assertEqual(summary[10]["total"], "")
        self.assertEqual(summary[10]["known"], "289430.00")
        self.post(
            "review", dict(self.review, note="=1+1", evidence="凭据 A\n凭据 B", amount=-12345)
        )
        alerts = {r["key"]: r for r in csv.DictReader(StringIO(self.download("alerts")))}
        self.assertEqual(alerts["202610-P03:HC:mom"]["value"], "11")
        spend = alerts[self.key]
        self.assertEqual(spend["amount_usd"], "-123.45")
        self.assertEqual(spend["value"], "65000.00")
        self.assertEqual(spend["note"], "'=1+1")
        self.assertEqual(spend["evidence"], "凭据 A 凭据 B")
        self.assertEqual(spend["revision"], "1")

    def test_local_json_request_contract(self):
        self.request("GET", "/api/view", 403, headers={"Origin": "http://localhost:1"})
        self.request("GET", "/api/view?plan=base&plan=r2", 400)
        self.request("GET", "/api/unknown", 404)
        headers = {"Content-Type": "application/json"}
        self.request("POST", "/api/ask", 403, b"{}", headers)
        headers["X-Cost"] = "1"
        for body in (b"[]", b'{"turn":0,"turn":1}', b'{"turn":NaN}', b"bad-json"):
            with self.subTest(body=body):
                self.request("POST", "/api/ask", 400, body, headers)
        self.assertEqual(self.get("view")["epoch"], self.epoch)
