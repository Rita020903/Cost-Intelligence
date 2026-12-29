"""Join the live dashboard to review revisions from the same snapshot."""

import csv
import io
import unicodedata
from decimal import Decimal

from . import analytics as a, data, workflow
from .store import Conflict


def check_epoch(state, q):
    if "epoch" in q and str(state["epoch"]) != q["epoch"]:
        raise Conflict("账本已切换。请刷新后重试。")


def view(state, query):
    check_epoch(state, query)
    rows = state["rows"]
    result = a.report(rows, query)
    for signal in result["alerts"]:
        review = state["reviews"].get(signal["key"])
        signal["review"] = review
        if review:
            signal["status"] = review["status"]
    grid = a.month_grid(rows, result["q"])
    return {
        **result,
        **{k: state[k] for k in ("version", "epoch", "name", "demo", "snapshots")},
        "options": a.options(rows),
        "grid": grid,
        "annual": a.annual(grid),
        "status": workflow.STATUS,
        "next": workflow.NEXT,
        "tags": workflow.TAGS,
        "rules": a.RULES,
        "plans": a.PLANS,
        "costs": a.COSTS,
    }


def records(state, query):
    check_epoch(state, query)
    ids = query.get("ids", "").split(",")
    if not ids[0] or len(ids) > 100:
        raise ValueError("请选 1 到 100 条底表记录。")
    lookup = {r["id"]: r for r in state["rows"]}
    if not all(k in lookup for k in ids):
        raise ValueError("当前快照中缺少指定的记录。")
    return [lookup[k] for k in ids]


def safe(value):
    if isinstance(value, str):
        value = " ".join(value.splitlines())
        if unicodedata.normalize("NFKC", value).lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
    return value


def usd(value):
    return Decimal(value).scaleb(-2) if value is not None else None


def export_csv(state, query):
    check_epoch(state, query)
    kind = query["kind"]
    if kind == "template":
        return data.template()
    if kind == "source":
        return data.csv_text(state["rows"])
    v = view(state, query)
    if kind == "ledger":
        return data.csv_text(p["row"] for p in v["projects"])
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    if kind == "summary":
        amounts = [
            "known",
            "total",
            "base",
            "budget",
            "gap",
            "bpo",
            "crowd",
            "external",
            "inside",
            "machine",
            "billed",
            "cph",
            "cpc",
        ]
        others = ["fte", "hc", "output", "seconds", "missing", "missing_plan", "missing_billed"]
        writer.writerow(["month", "plan", *amounts, *others])
        for m in v["grid"]:
            writer.writerow(
                [m["month"], m["plan"], *(usd(m[k]) for k in amounts), *(m[k] for k in others)]
            )
    elif kind == "alerts":
        writer.writerow(
            [
                "key",
                "month",
                "project",
                "rule",
                "basis",
                "unit",
                "value",
                "reference",
                "delta",
                "status",
                "tags",
                "note",
                "evidence",
                "amount_usd",
                "owner",
                "due",
                "action",
                "followup",
                "revision",
                "saved_at",
            ]
        )
        for s in v["alerts"]:
            r = s["review"] or {}
            amounts = [s[k] for k in ("value", "reference", "delta")]
            row = [
                s["key"],
                s["month"],
                s["project"],
                s["title"],
                s["basis"],
                s["unit"],
                *(amounts if s["unit"] == "hc" else map(usd, amounts)),
                v["status"][s["status"]],
                " / ".join(r.get("tags", [])),
                r.get("note"),
                r.get("evidence"),
                usd(r.get("amount")),
                *(r.get(k) for k in ("owner", "due", "action", "followup", "rev", "at")),
            ]
            writer.writerow(map(safe, row))
    else:
        raise ValueError("未知导出类型。")
    return out.getvalue()
