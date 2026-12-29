"""Round-trip and validation checks for local snapshot files."""

import csv
from io import StringIO
from unittest import TestCase
from cost import data


def raw_book(*rows):
    # Write literal input cells so that the exporter cannot escape bad test data.
    text = StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=data.FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue()


class DemoTests(TestCase):
    def test_whole_book(self):
        rows = data.seeds()
        self.assertEqual(len(rows), 108)
        self.assertEqual(len({r["id"] for r in rows}), 108)
        self.assertEqual(data.parse_csv(data.csv_text(rows)), rows)
        rows[0]["bpo"] = 0
        self.assertNotEqual(rows, data.seeds())

    def test_cost_example(self):
        rows = data.seeds()
        october = [r for r in rows if r["month"] == "2026-10"]
        self.assertEqual(sum(r["r2"] for r in october), 30060000)
        self.assertEqual(
            sum(r[k] for r in october for k in ("bpo", "inside", "machine", "crowd")), 30890000
        )
        self.assertEqual(sum(r["billed"] - r["bpo"] - r["crowd"] for r in october), 35000)
        self.assertTrue(any(r["machine"] == 0 for r in october))
        by_id = {r["id"]: r for r in rows}
        self.assertEqual(
            [by_id[k]["bpo"] / by_id[k]["fte"] for k in ("202609-P01", "202610-P01")],
            [200000, 240000],
        )
        self.assertEqual([by_id[k]["hc"] for k in ("202609-P03", "202610-P03")], [8, 11])

    def test_coverage_by_month(self):
        rows = data.seeds()
        for i in range(1, 13):
            group = [r for r in rows if r["month"] == f"2026-{i:02d}"]
            self.assertEqual(len(group), 9)
            self.assertEqual(sum(r["r1"] is not None for r in group), 9 if i >= 4 else 0)
            self.assertEqual(
                sum(r["r2"] is not None for r in group), 8 if i == 11 else 9 if i >= 8 else 0
            )
            for key in ("machine", "billed"):
                self.assertEqual(sum(r[key] is None for r in group), 1 if i > 10 else 0)

    def test_standalone_template(self):
        rows = data.parse_csv(data.template())
        self.assertEqual(
            [r["id"] for r in rows], ["202609-P01", "202609-P03", "202610-P01", "202610-P03"]
        )
        self.assertEqual(data.template(), data.csv_text(rows))


class CsvTests(TestCase):
    def setUp(self):
        self.first, _, self.next, _ = csv.DictReader(StringIO(data.template()))

    def test_dollar_units_and_optional_cells(self):
        book = raw_book(
            dict(
                self.first,
                bpo="0.29",
                inside="12.3",
                machine="0",
                billed="",
                output="",
                seconds="",
                fte="1.75",
                event='核对, "引号"',
            )
        )
        rows = data.parse_csv("\ufeff" + book)
        self.assertEqual(
            [
                rows[0][k]
                for k in ("bpo", "inside", "machine", "billed", "output", "seconds", "fte")
            ],
            [29, 1230, 0, None, None, None, 1.75],
        )
        self.assertEqual(data.parse_csv(data.csv_text(rows)), rows)

    def test_duplicates_and_order(self):
        self.assertEqual(
            data.parse_csv(raw_book(self.next, dict(self.first, bpo="30000"), self.first)),
            data.parse_csv(raw_book(self.first, self.next)),
        )
        for change in ({"bpo": "0"}, {"id": "NEW"}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "第 3 行"):
                data.parse_csv(raw_book(self.first, dict(self.first, **change)))

    def test_stable_project(self):
        for field in ("line", "owner", "vendor", "language"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "保持一致"):
                data.parse_csv(raw_book(self.first, dict(self.next, **{field: "其他"})))

    def test_invalid_cells(self):
        bad = {
            "id": ("", "字", "项目/1", "-1", "A" * 49),
            "month": ("2026-13", "2026-1", "2026-00", "0000-01"),
            "project": ("", " " * 10, "项" * 49),
            "event": ("内\n容", "\x00", "\u200b测试", "字" * 241),
            "bpo": ("", "-1", "0.123", "NaN", "1e5", "1,000", "100000000", "Infinity"),
            "hc": ("0.5", "1000000000", ""),
            "fte": ("-0.1", "1e4", ""),
            "output": ("-1", "0.1"),
            "seconds": ("4.125", "nan"),
        }
        for field, values in bad.items():
            for value in values:
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaisesRegex(ValueError, field),
                ):
                    data.parse_csv(raw_book(dict(self.first, **{field: value})))

    def test_budget_pairs(self):
        for plan in ("r1", "r2", "base"):
            for change in (
                {plan: ""},
                {plan + "_inside": ""},
                {plan: "1", plan + "_inside": "1.01"},
            ):
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, plan):
                    data.parse_csv(raw_book(dict(self.first, **change)))

    def test_shared_pool(self):
        shared = next(
            row
            for row in data.seeds()
            if row["project"] == "共享资源" and row["month"] == "2026-10"
        )
        for key in (
            "bpo",
            "inside",
            "crowd",
            "base_inside",
            "r1_inside",
            "r2_inside",
            "fte",
            "fte_goal",
            "hc",
            "hc_goal",
            "output",
            "seconds",
            "seconds_goal",
            "billed",
        ):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "共享资源"):
                data.parse_csv(data.csv_text([dict(shared, **{key: 1})]))

    def test_formula_text(self):
        row = data.parse_csv(data.template())[0]
        for text in ("=1+1", " +1", "-2", "@SUM(A1)", "\t=3", " ＝4"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "event"):
                    data.parse_csv(raw_book(dict(self.first, event=text)))
                exported = data.csv_text([dict(row, event=text)])
                self.assertEqual(next(csv.DictReader(StringIO(exported)))["event"], "'" + text)

    def test_csv_structure_and_limits(self):
        header = raw_book()
        for text in (
            "",
            header,
            "bad,header",
            header + '1,"test',
            header + "1,2",
            header + "\n" * (data.MAX_ROWS + 1),
            "a" * 3000001,
        ):
            with self.subTest(length=len(text)), self.assertRaises(ValueError):
                data.parse_csv(text)
