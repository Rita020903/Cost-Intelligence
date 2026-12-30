"""One calculation path for the dashboard, export, reviews and grounded follow-ups."""

from decimal import Decimal, ROUND_HALF_UP
import re

DIMS = ("project", "line", "owner", "vendor", "language")
PLANS = {"auto": "自动选版", "base": "年初预算", "r1": "滚动预测 R1", "r2": "滚动预测 R2"}
COSTS = {"bpo": "外包人力", "inside": "内部人力", "crowd": "众测", "machine": "机器"}
RULES = {
    "UNPLANNED": (
        "total",
        "零预算有支出",
        "同月计划为零，已登记成本大于零",
        "核对立项审批及预算版本。基准为零，仅显示金额。",
    ),
    "SPEND": (
        "total",
        "项目超支",
        "高于同月预算或预测至少 10%",
        "核查工作量、采购单和账期，确认超支是否属于已批准的增量。",
    ),
    "LABOR": (
        "inside",
        "内部人力偏离",
        "对同月人力预算或预测偏差至少 ±15%",
        "对照调岗记录、入离职时间和费用分摊依据。",
    ),
    "CPH": (
        "cph",
        "CPH 波动",
        "外包 CPH 环比波动至少 ±12%",
        "核对外包人力账单、有效 FTE 与排班变化，不含众测。",
    ),
    "HC": (
        "hc",
        "内部人数变化",
        "月末 HC 环比变化至少 3 人且至少 ±15%",
        "检查人员名册、统计时点与临时支援记录。",
    ),
}


def options(rows):
    return {k: sorted({r[k] for r in rows}) for k in ("month", *DIMS)}


def previous(month):
    y, m = map(int, month.split("-"))
    return f"{y - 1:04d}-12" if m == 1 else f"{y:04d}-{m - 1:02d}"


def normalize(rows, query):
    if not isinstance(query, dict):
        raise ValueError("筛选条件必须为对象。")
    opts = options(rows)
    dates = opts["month"]
    full = [
        m
        for m in dates
        if all(
            r["machine"] is not None and r["billed"] is not None for r in rows if r["month"] == m
        )
    ]
    default = (full or dates or ["2026-10"])[-1]
    month = query.get("month", "")
    if month == "":
        month = default
    if not isinstance(month, str) or not re.fullmatch(r"[1-9][0-9]{3}-(?:0[1-9]|1[0-2])", month):
        raise ValueError("月份须为 YYYY-MM。")
    plan = query.get("plan", "auto")
    if not isinstance(plan, str) or plan not in PLANS:
        raise ValueError("对比版本无效。")
    result = dict(month=month, plan=plan)
    for k in DIMS:
        v = query.get(k, "")
        if not isinstance(v, str) or (v and v not in opts[k]):
            raise ValueError("找不到所选范围，请检查筛选条件。")
        result[k] = v
    return result


def same_scope(row, q):
    return all(not q.get(k) or row[k] == q[k] for k in DIMS)


def select(rows, q):
    return [r for r in rows if r["month"] == q["month"] and same_scope(r, q)]


def resolve(rows, month, plan):
    if plan != "auto":
        return plan
    for k in ("r2", "r1"):
        if any(
            r[k] is not None and r["project"] != "共享资源" for r in rows if r["month"] == month
        ):
            return k
    return "base"


def ratio(x, y):
    if x is None or y is None or y == 0:
        return None
    return round(x / y, 8)


def diff(x, y):
    return None if x is None or y is None else round(x - y, 6)


def rate(x, y):
    return ratio(diff(x, y), y)


def unit(x, y):
    if x is None or not y:
        return None
    return int((Decimal(str(x)) / Decimal(str(y))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def total(items, key):
    if not items or any(r[key] is None for r in items):
        return None
    result = sum(r[key] for r in items)
    return round(result, 4) if isinstance(result, float) else result


def stats(items, month, plan):
    """Amounts are integer cents. Never turn incomplete costs into a total."""
    work = [r for r in items if r["project"] != "共享资源"]
    out = {
        k: total(items, k) for k in (*COSTS, "base", "billed", "fte", "fte_goal", "hc", "hc_goal")
    }
    out["output"] = total(work, "output")
    for k in ("seconds", "seconds_goal"):
        out[k] = (
            round(sum(r[k] * r["output"] for r in work if r["output"]) / out["output"], 2)
            if out["output"] and all(r[k] is not None or r["output"] == 0 for r in work)
            else None
        )
    miss = sum(r["machine"] is None for r in items)
    known = sum(r[k] or 0 for r in items for k in COSTS) if items else None
    out.update(
        month=month,
        count=len(items),
        plan=plan,
        missing=miss,
        known=known,
        total=known if not miss else None,
        budget=total(items, plan),
        budget_inside=total(items, plan + "_inside"),
        missing_plan=sum(r[plan] is None for r in items),
        missing_billed=sum(r["billed"] is None for r in items),
        external=(out["bpo"] + out["crowd"]) if items else None,
    )
    inside_gap = diff(out["inside"], out["budget_inside"])
    gap = diff(out["total"], out["budget"])
    out.update(
        gap=gap,
        inside_gap=inside_gap,
        other_gap=diff(gap, inside_gap),
        remaining=diff(out["budget"], out["total"]),
        execution=ratio(out["total"], out["base"]),
        cph=unit(out["bpo"], out["fte"]),
        cpc=unit(out["total"], out["output"]),
        fee_gap=diff(out["billed"], out["external"]),
    )
    matched = [r for r in work if r["billed"] is not None]
    out["matched_count"] = len(matched)
    out["matched_billed"] = total(matched, "billed")
    out["matched_external"] = sum(r["bpo"] + r["crowd"] for r in matched) if matched else None
    out["matched_gap"] = diff(out["matched_billed"], out["matched_external"])
    return out


def triggers(current, prior, row):
    results = []
    for code, (metric, title, label, hint) in RULES.items():
        if row["project"] == "共享资源" and code != "UNPLANNED":
            continue
        compare = code in ("SPEND", "LABOR", "UNPLANNED")
        value = current[metric]
        ref = (
            current["budget_inside" if code == "LABOR" else "budget"] if compare else prior[metric]
        )
        if code == "UNPLANNED":
            # All components are nonnegative. A known subtotal already proves spend.
            value = current["known"]
            if ref != 0 or not value:
                continue
        elif value is None or not ref:
            continue
        delta = diff(value, ref)
        pct = rate(value, ref)
        if not {
            "UNPLANNED": True,
            "SPEND": delta * 100 >= 10 * ref,
            "LABOR": abs(delta) * 100 >= 15 * ref,
            "CPH": abs(delta) * 100 >= 12 * ref,
            "HC": abs(delta) >= 3 and abs(delta) * 100 >= 15 * ref,
        }[code]:
            continue
        basis = PLANS[current["plan"]] if compare else prior["month"] + " 环比"
        key = ":".join((row["id"], code, current["plan"] if compare else "mom"))
        results.append(
            dict(
                key=key,
                row_id=row["id"],
                project=row["project"],
                month=row["month"],
                code=code,
                metric=metric,
                label=label,
                title=title,
                value=value,
                reference=ref,
                delta=delta,
                rate=pct,
                basis=basis,
                hint=hint,
                unit="hc" if code == "HC" else "usd",
                status="pending",
                event=row["event"],
            )
        )
    return results


def bridge(projects):
    """Reconcile non-overlapping project gaps to the scope's net gap."""
    if not projects or any(p["gap"] is None for p in projects):
        return None
    largest = max(projects, key=lambda p: p["gap"])
    over = sum(max(p["gap"], 0) for p in projects)
    under = sum(min(p["gap"], 0) for p in projects)
    return dict(
        over=over,
        under=under,
        net=over + under,
        largest=largest["name"],
        leader=largest["gap"],
        others=over + under - largest["gap"],
    )


def month_stats(rows, q, roster=None):
    """Apply a declared monthly roster or flag possible departures from last month."""
    received = select(rows, q)
    month = q["month"]
    out = stats(received, month, resolve(rows, month, q["plan"]))
    names = {r["project"] for r in received}
    if roster is not None and month in roster:
        catalog = {r["project"]: r for r in rows}
        # An entirely unseen name has no dimensions. Hold the unfiltered rollup.
        expected = {n for n in roster[month] if same_scope(catalog.get(n, dict.fromkeys(DIMS)), q)}
        basis = "roster"
    else:
        prior = select(rows, {**q, "month": previous(month)})
        expected = names | {r["project"] for r in prior} if received or any(
            r["month"] == month for r in rows) else names
        basis = "previous" if prior and expected else "unknown"
    missing = sorted(expected - names)
    out.update(missing_rows=missing, coverage_basis=basis, expected_rows=len(expected))
    if missing:
        # Retain known subtotal, never publish an incomplete total or variance.
        for metric in ("total", "budget", "base", "budget_inside", "gap", "remaining",
                       "execution", "inside_gap", "other_gap", "cpc", "cph"):
            out[metric] = None
    return out


def report(rows, q, roster=None):
    q = normalize(rows, q)
    current = select(rows, q)
    month = q["month"]
    p = previous(month)
    before = select(rows, {**q, "month": p})
    plan = resolve(rows, month, q["plan"])
    oldplan = resolve(rows, p, q["plan"])
    by_project = {r["project"]: r for r in before}
    snapshots = []
    alerts = []
    for r in current:
        name = r["project"]
        a = stats([r], month, plan)
        b = stats([by_project[name]] if name in by_project else [], p, oldplan)
        signals = triggers(a, b, r)
        alerts.extend(signals)
        snapshots.append(dict(**a, name=name, prior=b, row=r, signals=[v["key"] for v in signals]))
    now = month_stats(rows, q, roster)
    old = month_stats(rows, {**q, "month": p}, roster)
    comparable = bool(current) and set(by_project) == {r["project"] for r in current}
    return dict(
        q=q,
        current=now,
        prior=old,
        comparable=comparable and not (now["missing_rows"] or old["missing_rows"]),
        bridge=None if now["missing_rows"] else bridge(snapshots),
        projects=sorted(snapshots, key=lambda v: -v["known"]),
        alerts=alerts,
    )


def month_grid(rows, q, roster=None):
    """Return all twelve natural months; omitted periods remain gaps."""
    year = q["month"][:4]
    grid = []
    for i in range(1, 13):
        m = f"{year}-{i:02d}"
        tile = month_stats(rows, {**q, "month": m}, roster)
        grid.append(tile)
    return grid


def annual(grid):
    # Amounts can accumulate. Headcounts cannot.
    months = [v for v in grid if v["count"]]
    complete = [v for v in months if v["total"] is not None]
    paired = [v for v in complete if v["budget"] is not None]
    return dict(
        months=len(months),
        filled=len(complete),
        matched=len(paired),
        base=total(months, "base") if len(months) == 12 else None,
        recorded_base=total(months, "base"),
        actual=total(complete, "total"),
        matched_cost=total(paired, "total"),
        matched_budget=total(paired, "budget"),
        gap=diff(total(paired, "total"), total(paired, "budget")),
        last=months[-1]["month"] if months else None,
    )
