"""Offline before/after application checks on the public ledger, independent of Qwen."""
import argparse
import json
from pathlib import Path

from cost import analytics, chat, data

OCT = "2026-10"
BASELINE = Path(__file__).with_name("docs") / "product-baseline.json"


def run():
    ledger = data.seeds()
    results = []

    def record(code, task, observed, expected, evidence):
        results.append(dict(id=code, task=task, observed=observed, expected=expected,
                            passed=observed == expected, evidence=evidence))

    def check_dialogue(code, questions, project, metric, amount, month, plan="auto", clarify=False):
        ctx = dict(month=OCT, plan=plan)
        trace = []
        for q in questions:
            reply = chat.answer(ledger, q, ctx, {})
            ctx = reply["context"]
            trace.append(dict(question=q, title=reply["title"], first_line=reply["text"].splitlines()[0],
                              clarify=reply["clarification"], refs=reply["refs"]))
        p = "海风字幕" if project == "P01" else "晨星配音"
        ref = f"2026{month:02}-{project}"
        expected = dict(project=p, month=f"2026-{month:02}", metric=metric, plan=plan,
                        value=True, citation=True, clarified=clarify)
        observed = dict(project=ctx.get("project"), month=ctx.get("month"), metric=ctx.get("metric"),
                        plan=ctx.get("plan"), value=amount in trace[-1]["first_line"],
                        citation=bool(reply["refs"]) and reply["refs"][0] == ref and
                        all(r.endswith("-" + project) for r in reply["refs"]),
                        clarified=any(r["clarify"] and not r["refs"] for r in trace[:-1]))
        record(code, f"{ref} {metric} {amount}", observed, expected, trace)

    for language, listing, cph, morning, sea, prev, first, machine, advance in [
        ("ZH", "10月超支的项目有哪些？", "它的 CPH 呢？", "晨星配音", "海风字幕", "上月呢？",
         "哪个项目超预算最多？", "10月海风字幕的机器费是多少？", "下个月呢？"),
        ("EN", "Which projects were over budget in October?", "What's its CPH?",
         "Morningstar Dubbing", "Seabreeze Subtitles", "Last month?",
         "Which project is most over budget?", "What was the machine cost of Seabreeze Subtitles in October?",
         "Next month?"),
    ]:
        unit = " / FTE·月"
        check_dialogue(language+"1", [listing, cph, morning], "P03", "cph", "$1,909.09"+unit, 10, clarify=True)
        check_dialogue(language+"2", [listing, cph, sea, prev], "P01", "cph", "$2,000.00"+unit, 9, "r2", True)
        check_dialogue(language+"3", [first, cph], "P01", "cph", "$2,400.00"+unit, 10)
        check_dialogue(language+"4", [machine, prev], "P01", "machine", "$2,100.00", 9)
        check_dialogue(language+"5", [machine, prev, advance], "P01", "machine", "$7,000.00", 10)

    missing = [r for r in ledger if r["id"] != "202610-P01"]
    sea = next(r for r in ledger if r["id"] == "202610-P01")
    for code, rows, known, gap, alert in [
        ("L1", ledger, 30890000, 830000, False),
        ("L2", missing, 24390000, None, False),
        ("L3", [dict(sea, r2=0, r2_inside=0)], 6500000, 6500000, True),
        ("L4", [dict(sea, r2=0, r2_inside=0, machine=0, inside=0, bpo=0, crowd=0)], 0, 0, False),
        ("L5", [dict(sea, machine=None)], 5800000, None, False),
        ("L6", [dict(sea, r2=None, r2_inside=None)], 6500000, None, False),
    ]:
        ctx = dict(month=OCT, plan="r2")
        report = analytics.report(rows, ctx)
        stat = report["current"]
        notices = chat.answer(rows, "有哪些缺口？", ctx, {})["text"]
        evidence = chat.answer(rows, "超预算多少？", ctx, {})["text"]
        observed = dict(known=stat["known"], gap=stat["gap"], zero_alert=any(a["code"]=="UNPLANNED"
                        for a in report["alerts"]), missing_project="海风字幕" in notices and
                        "整行" in notices, bridge=report["bridge"] is not None)
        expected = dict(known=known, gap=gap, zero_alert=alert, missing_project=code=="L2", bridge=gap is not None)
        record(code, "Ledger checks in cents", observed, expected, [notices, evidence])
    return results


def spec(rows):
    """Compare the questions and the expected observations, never the model study."""
    return [(r["id"], r["task"], r["expected"],
             [e["question"] for e in r["evidence"] if isinstance(e, dict)]) for r in rows]


def print_scores(rows, title):
    for group in ("ZH", "EN", "L", ""):
        cases = [r for r in rows if r["id"].startswith(group)]
        print(f"{title} {group or 'ALL'} {sum(r['passed'] for r in cases)}/{len(cases)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, help="Write this run to a new JSON file")
    args = parser.parse_args()
    rows = run()
    if BASELINE.exists():
        old = json.loads(BASELINE.read_text(encoding="utf-8"))
        if spec(old) != spec(rows):
            raise ValueError("Case definitions diverged from the baseline")
        print_scores(old, "Baseline")
    print_scores(rows, "Current")
    for r in rows:
        if not r["passed"]:
            print(r["id"], r["observed"])
    if args.save:
        with args.save.open("x", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False)
            f.write("\n")


    if not args.save and not all(r["passed"] for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
