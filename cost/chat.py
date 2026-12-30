"""Read-only local question interpreter. Every answer queries the active snapshot."""

from decimal import Decimal
import re
import unicodedata

from . import analytics, english, workflow

DIMENSIONS = {
    "project": "项目",
    "line": "业务线",
    "owner": "负责人",
    "vendor": "供应商",
    "language": "语种",
}
PLANS = {"auto": "自动", "base": "年初预算", "r1": "R1 滚动预测", "r2": "R2 滚动预测"}
METRICS = {
    "total": "总成本",
    "external": "BPO 总账",
    "bpo": "BPO 人力成本",
    "crowd": "众测成本",
    "machine": "机器成本",
    "inside": "内部人力成本",
    "fte": "BPO FTE",
    "hc": "内部 HC",
    "output": "有效产出",
    "seconds": "AHT",
    "cph": "BPO CPH",
    "cpc": "CPC",
    "budget": "计划金额",
    "gap": "成本偏差",
    "remaining": "计划余额",
    "billed": "外包账单",
    "execution": "年初预算执行率",
    "fee_gap": "外包账单与总账差额",
}
UNITS = {
    "hc": "人",
    "fte": " FTE",
    "output": " 件",
    "seconds": " 秒",
    "cph": " / FTE·月",
    "cpc": " / 件",
}
DEFAULTS = ["总成本是多少？", "哪个项目超预算最多？", "有哪些异常？"]
INTENTS = ("value", "why", "ranking", "alerts", "missing")
RANKS = (
    "growth",
    "decline",
    "highest",
    "lowest",
    "over",
    "least_over",
    "increase_rate",
    "decrease_rate",
)
CHANGES = ("growth", "decline", "increase_rate", "decrease_rate")
# Match the more specific term first. In particular BPO alone is the ledger.
TERMS = (
    ("cph", r"(?:bpo|外包)?cph"),
    ("cpc", r"cpc|单件成本|单位产出成本"),
    ("fte", r"(?:bpo|外包)?fte|(?:bpo|外包)(?:人数|人头)"),
    ("hc", r"(?:inhouse|内部|自有|ih)?hc|(?:inhouse|内部|自有|ih)(?:人数|人头|编制)"),
    ("seconds", r"aht|平均处理时长"),
    ("output", r"有效产出|产出量?|产量"),
    ("execution", r"(?:预算)?(?:执行率|使用率|消耗率)"),
    ("remaining", r"预算余额|剩余预算|预算剩余|预算还有|余额|还剩|结余"),
    ("fee_gap", r"(?:bpo|外包)?(?:对账|账单(?:和总账|与总账)?(?:差额|偏差|差异|差距))"),
    (
        "gap",
        r"超(?:出|了)?(?:预算|计划|滚测|预测)|超支|超额|(?:预算|滚测|预测|计划)(?:差额|偏差|差异|差距|缺口)|差额|偏差|差异",
    ),
    ("machine", r"机器(?:费用?)?|机算|算力"),
    ("crowd", r"众测|众包"),
    ("billed", r"(?:bpo|外包)?(?:结算单|发票|账单|已结算)"),
    ("inside", r"(?:inhouse|内部|自有|ih)(?:人力|人工)?(?:费用?)?"),
    ("bpo", r"(?:bpo|外包)(?:直接)?人力|外包人工"),
    ("external", r"bpo|外包|总账"),
    ("budget", r"预算|滚测|滚动预测|预测|计划"),
    ("total", r"总成本|全部成本|总支出|成本|支出|实际|金额|总费用|费用|花费|花了"),
)
# Only known vocabulary may accompany dimensions. Unparsed names are not silently dropped.
PHRASES = (
    "帮我看看|帮我查一下|帮忙|给我|看一下|查一下|告诉我|请问|我想知道|想了解|能否|可以|"
    "我说的是|改看|再换成|如果|切换到|改成|换成|换到|换为|切到|改为|改用|换用|使用|用|查询|比较|对比|显示|查看|看看|只看|仅看|"
    "列出|清单|为什么|怎么回事|怎么了|怎么|什么|原因|人工归因|归因|解释|分析|拆解|核查|核实|已有|证据|依据|建议|复核|状态|结论|详情|贡献|一下|分别|"
    "涨幅|增幅|涨得|涨了|下降|减少|增加|上涨|上升|增长|降低|下降|跌幅|下跌|"
    "同比|环比|相比|排名|排行|排序|排第|排在|前几|前三|第一|top[13]?|最高|最低|波动|变化|"
    "最多|最大|最少|最小|哪一个|哪几个|哪些|哪个|有多少|是多少|多少钱|几个人|多少|怎样|如何|"
    "有没有|是否|有哪些|有什么|触发|异常|预警|风险|问题|缺失值|缺失|缺口|缺数|缺了|缺少|未到|没到|"
    "上一个月|上个月|上月|前月|本月|这个月|当月|同期|该月|项目|业务线|负责人|供应商|厂商|"
    "语种|语言|版本|口径|基准|相对|实际|累计|已发生|发生|一共|合计|总计|当前|范围|"
    "这个|那个|其中|它的|这项|该项|相关|具体|数据|请|问|查|看|算|跟|对|比|与|和|各|"
    "的|在|还|那|呢|吗|呀|啊|吧|啦|为|是|有|了|都|就|又|从|按|要|涨|跌|得|它|几|缺|"
    "？|[?。，,:、！!（）()；;‘’“”\"'%]"
)
FILLER = re.compile(PHRASES)
MONTH = re.compile(
    r"(?:(\d{4})年)?(\d{1,2}|十二|十一|十|[一二三四五六七八九])月份?|(?<!\d)(\d{4})[-/](\d{1,2})(?!\d)月?"
)
CN_MONTHS = {v: i for i, v in enumerate("一 二 三 四 五 六 七 八 九 十 十一 十二".split(), 1)}
NEXT_MONTH = re.compile(r"下一个月|下个月|下月")
RELATIVE = re.compile(r"上一个月|上个月|上月|前月")
PLAN_PATTERNS = {
    "base": r"年初预算|年初|初始预算|base",
    "r1": r"r1(?!\d)|第一版预测",
    "r2": r"r2(?!\d)|第二版预测",
    "auto": r"自动选择|自动|最新滚测|最新预测|最新滚动预测",
}


class Clarify(ValueError):
    """A supported dimension or question could not be resolved uniquely."""


class NeedProject(Clarify):
    """Keep the requested metric while the user supplies the missing project."""

    def __init__(self, query, metric, candidates):
        super().__init__("无法确定指的是哪个项目。请写明项目名，或选择全部项目。")
        self.context = dict(query, metric=metric, intent="value", pending_project=True,
                            candidates=candidates)


def compact(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value)).casefold()


def scope(rows, context):
    if not isinstance(context, dict):
        raise ValueError("请提供有效的提问范围。")
    query = {k: context[k] for k in (*DIMENSIONS, "month", "plan") if k in context}
    if not all(isinstance(v, str) for v in query.values()):
        raise ValueError("提问范围的字段必须是文本。")
    return analytics.normalize(rows, query)


def extract_names(text, q, options):
    resets = {
        "project": "项目",
        "line": "业务线",
        "owner": "负责人",
        "vendor": "供应商",
        "language": "语种|语言",
    }
    changed = False
    for key, label in resets.items():
        pat = rf"(?:全部|所有|不限|各个|各)(?:{label})|(?:{label})(?:不限|全部)"
        if re.search(pat, text):
            q[key] = ""
            text = re.sub(pat, " ", text)
            changed = True
    choices = {}
    for key in DIMENSIONS:
        for original in options[key]:
            if original:
                choices.setdefault(compact(original), []).append((key, original))
    found = set()
    for token in sorted(choices, key=len, reverse=True):
        if not token or token not in text:
            continue
        if len(choices[token]) != 1:
            raise Clarify("名称对应多个范围。请从看板筛选后重新提问。")
        key, name = choices[token][0]
        if key in found:
            raise Clarify("一次只能比较一个" + DIMENSIONS[key] + "范围。请分别提问。")
        q[key] = name
        found.add(key)
        text = text.replace(token, " ")
    return text, changed or bool(found)


def period(match, year_default):
    year, mon, year2, mon2 = match.groups()
    month = CN_MONTHS.get(mon) or int(mon or mon2)
    y = int(year or year2 or year_default)
    if not 1 <= month <= 12 or y < 1000:
        raise Clarify("请输入有效的年份和 1 到 12 月。")
    return f"{y}-{month:02d}"


def parse(rows, question, context):
    q = scope(rows, context)
    metric = context.get("metric", "total")
    if not isinstance(metric, str) or metric not in METRICS:
        metric = "total"
    options = analytics.options(rows)
    text = compact(english.normalize(question, options)).replace("上月份", "上月")
    changed = False
    reset = bool(re.search("重置|清空筛选|全部范围|全局", text))
    if reset:
        q.update(dict.fromkeys(DIMENSIONS, ""))
        q["plan"] = "auto"
        metric = "total"
        changed = True
        text = re.sub("重置(?:筛选|条件)?|清空筛选|全部范围|全局", " ", text)
    all_projects = bool(re.search(r"(?:全部|所有|不限|各个|各)项目|项目(?:不限|全部)", text))
    text, named = extract_names(text, q, options)
    changed |= named
    # Keep a project reference separate from metric parsing. A month change can
    # safely follow one project while a bare "last month?" repeats the ranking.
    text = re.sub(r"(?:这个?|那个?|该|首位)项目|该项", "它", text)
    refers = "它" in text
    if re.search("同比|季度|全年|累计|年末|平均每月|年度", text):
        raise Clarify("问答按单个自然月计算，支持相邻月份环比。全年数据可在预算页查看。")
    dates = list(MONTH.finditer(text))
    relative = bool(RELATIVE.search(text))
    compare = bool(re.search("环比|相比|比较|对比|比上|比前", text))
    forward = NEXT_MONTH.search(text)
    if forward and (relative or dates or compare):
        raise Clarify("请指定一个月份。我会另列上一个自然月作比较。")
    if len(dates) == 2 and text[dates[0].end() : dates[1].start()].strip() == "比":
        start = period(dates[0], q["month"][:4])
        prev = analytics.previous(start)
        if prev == period(dates[1], prev[:4]):
            dates = dates[:1]
            text = re.sub("多了|少了", "", text)
    if len(dates) > 1 or (dates and relative and not compare):
        raise Clarify("请指定一个月份。我会另列上一个自然月作比较。")
    if forward:
        year, mon = map(int, q["month"].split("-"))
        if year == 9999 and mon == 12:
            raise Clarify("请输入有效的年份和 1 到 12 月。")
        q["month"] = f"{year + (mon == 12):04}-{mon % 12 + 1:02}"
        text = NEXT_MONTH.sub(" ", text)
        changed = True
    elif dates:
        q["month"] = period(dates[0], q["month"][:4])
        text = MONTH.sub(" ", text)
        changed = True
    elif relative and (not compare or RELATIVE.match(text)):
        q["month"] = analytics.previous(q["month"])
        changed = True
    elif re.search("本月|当月|这个月", text):
        changed = True
    plans = [k for k, v in PLAN_PATTERNS.items() if re.search(v, text)]
    if len(plans) > 1:
        raise Clarify("请选择一个基准，年初预算、R1 或 R2。")
    compare_plan = bool(
        re.search(
            r"(?:相?比|与|和|较|对比|对照)(?:年初|初始|base|r[12]|最新|预算|滚测|预测|滚动预测|计划)",
            text,
        )
    )
    category = any(
        re.search(p, text)
        for k, p in TERMS
        if k not in ("total", "budget", "remaining", "gap", "execution", "fee_gap")
    )
    mentions_plan = (
        plans or compare_plan or re.search("预算|计划|滚测|预测|超支|超额|超了多少|超多少", text)
    )
    if category and mentions_plan and not re.search("缺|未到|没到", text):
        raise Clarify("计划问答只比较项目总额。请单独查询分项成本，或在项目里查看内部人力偏差。")
    if plans:
        q["plan"] = plans[0]
        if metric not in ("gap", "remaining", "execution"):
            metric = "budget"
        text = re.sub(PLAN_PATTERNS[plans[0]], " ", text)
        changed = True
    why = bool(
        re.search(
            "为什么|原因|怎么回事|怎么了|解释|拆解|依据|证据|建议|分析|贡献|核查|复核结论|人工归因",
            text,
        )
    )
    alerts = bool(re.search("异常|rca|归因|风险|预警|复核|核实", text))
    missing = bool(re.search("缺|未到|没到", re.sub("(?:预算|滚测|预测|计划)缺口", "", text)))
    # A list requests every matching overrun, regardless of word order.
    listing = bool(
        re.search(r"哪些项目|哪几个项目|项目(?:都)?(?:有|是)?哪(?:些|几个)|列出.*项目|项目清单", text)
        and re.search(r"超(?:了|出)?(?:预算|计划|预测|滚测)|超支|超额", text)
        and not re.search(r"最高|最低|最多|最大|最少|最小|前三|top", text)
    )
    ranking = listing or bool(
        re.search(
            "排名|排行|排序|最高|最低|最多|最大|最少|最小|前几|前三|top|哪个项目|哪一个项目|哪些项目|第一",
            text,
        )
    )
    if compare_plan or re.search("超了多少|超多少|超出多少", text):
        changed = True
        text = re.sub("超(?:了|出)?多少|相差|差了|多了|少了|超出|高|低|较|对照", " ", text)
        text += "偏差"
    # Resolve category-specific questions before generic words like “成本”.
    explicit = next((k for k, p in TERMS if re.search(p, text)), None)
    decomposition = why and bool(re.search("贡献|拆解", text))
    if decomposition and "fte" in text and ("成本" in text or metric == "cph"):
        explicit = "cph"
    elif decomposition and "产出" in text and ("成本" in text or metric == "cpc"):
        explicit = "cpc"
    if explicit:
        metric = explicit
    if not any((explicit, changed, why, alerts, missing, ranking, compare)):
        raise Clarify("请问一个月份、项目、指标或异常。也可以沿用上一轮继续问。")
    if (
        not decomposition
        and metric != "fee_gap"
        and re.search("[、和与](?:bpo|内部|inhouse|hc|fte|cph|cpc|众测|机器|外包|总成本)", text)
    ):
        raise Clarify("一次只查一个指标。请先选其中一个，再追问另一项。")
    if (
        not missing
        and re.search("机器|众测|bpo|外包|内部|inhouse", text)
        and re.search("预算|滚测|预测", text)
    ):
        raise Clarify("暂时只比较项目总成本和计划。请单独查询分项成本，或问项目超预算多少。")
    residual = re.sub("rca|" + "|".join(p for _, p in TERMS), " ", text)
    if FILLER.sub("", residual).strip():
        raise Clarify(
            "未识别完整的项目、范围或指标，暂不扩大查询范围。请使用看板里的完整名称和单个月份。"
        )
    choices = context.get("candidates")
    choices = ([name for name in choices if name in options["project"]][:6]
               if isinstance(choices, list) else [])
    if (context.get("pending_project") and not q["project"] and not reset
            and not all_projects and not ranking and not alerts and not missing):
        raise NeedProject(q, metric, choices)
    prior_rank = context.get("intent") == "ranking"
    if prior_rank and not ranking and (refers or (why and not changed)) and not reset and not named:
        winner = context.get("winner")
        if (not winner or winner not in options["project"] or context.get("multiple")
                or not any(r["project"] == winner for r in analytics.select(rows, scope(rows, context)))):
            raise NeedProject(q, metric, choices)
        q["project"] = winner
    elif refers and not q["project"]:
        raise NeedProject(q, metric, choices)
    if missing:
        intent = "missing"
    elif alerts and why:
        intent = "why"
    elif alerts:
        intent = "alerts"
    elif ranking:
        intent = "ranking"
    elif why:
        intent = "why"
    else:
        intent = "value"
    sort = "highest"
    if "跌幅" in text:
        sort = "decrease_rate"
    elif re.search("涨幅|增幅", text):
        sort = "increase_rate"
    elif re.search("跌|下降|减少|降低", text):
        sort = "decline"
    elif re.search("涨|环比|增长|上升|增加", text):
        sort = "growth"
    elif metric == "gap":
        sort = "least_over" if re.search("最少|最小|最低", text) else "over"
    elif re.search("最低|最少|最小", text):
        sort = "lowest"
    if not explicit and not (missing or alerts or why or ranking or compare) and changed:
        if context.get("intent") in ("alerts", "ranking", "missing") and not reset:
            intent = context["intent"]
            if context.get("rank") in RANKS:
                sort = context["rank"]
            listing = bool(context.get("listing"))
    parsed = {**q, "metric": metric, "intent": intent, "rank": sort}
    if listing and intent == "ranking":
        parsed["listing"] = True
    return parsed


def price(cents, signed=False):
    if cents is None:
        return "—"
    sign = "−" if cents < 0 else "+" if signed and cents > 0 else ""
    return sign + "$" + format(abs(Decimal(cents)) / 100, ",.2f")


def fmt(metric, n, signed=False):
    if n is None:
        return "—"
    if metric == "execution":
        return f"{n:.1%}"
    if metric in {"fte", "hc", "output", "seconds"}:
        number = format(abs(n), ",.2f").rstrip("0").rstrip(".")
        return ("−" if n < 0 else "+" if signed and n > 0 else "") + number + UNITS[metric]
    return price(n, signed) + UNITS.get(metric, "")


def compare_text(metric, current, prior):
    if prior is None:
        return "上月没有同口径可比值。"
    if metric == "execution":
        return f"上月为 {fmt(metric, prior)}，相差 {(current - prior) * 100:+.1f} 个百分点。"
    diff = current - prior
    delta = f"{diff / prior:+.1%}" if prior > 0 else "上月基数非正，变化率不可算"
    return f"上月为 {fmt(metric, prior)}，环比 {fmt(metric, diff, True)}（{delta}）。"


def coverage_message(stat):
    labels = stat["missing_rows"]
    why = ("应报名单缺整行" if stat["coverage_basis"] == "roster" else "上月存在、本月缺整行")
    return (f"{why} · " + "、".join(labels[:8]) + ("…" if len(labels) > 8 else "")
            + f"。已到 {stat['count']}/{stat['expected_rows']} 行，已知小计 {price(stat['known'])}。"
            + "请核实项目退出或漏报，暂不计算全范围偏差。")


def shortfall(stat, k):
    if not stat["count"]:
        return "该范围没有当月记录。"
    if k in ("total", "remaining", "gap", "execution", "cpc", "machine") and stat["missing"]:
        detail = f"机器费用缺 {stat['missing']} 笔，已知各项小计 {price(stat['known'])}，仅代表已记录部分。"
        return detail + "不能用零补齐。"
    if k in ("budget", "gap", "remaining"):
        return "同月所选计划存在缺口，不能按零计算，也不混入其他版本。"
    if k in ("billed", "fee_gap"):
        return "存在未到账单，不能把未知金额作为零处理。"
    if k in ("cph", "cpc", "seconds", "execution"):
        return "缺少可用的分母或数据不全，暂不能计算。"
    return "所选范围没有完整的可用数据。"


def arithmetic(result, metric):
    current, prior = result["current"], result["prior"]
    n = current[metric]
    if n is None:
        return shortfall(current, metric)
    explanation = ""
    if metric in ("cph", "cpc"):
        a, b = ("bpo", "fte") if metric == "cph" else ("total", "output")
        explanation = f"{METRICS[a]} {price(current[a])} ÷ {METRICS[b]} {fmt(b, current[b])}。"
        if metric == "cph":
            explanation += "分子不含众测。"
    elif metric == "external":
        explanation = f"人力 {price(current['bpo'])} + 众测 {price(current['crowd'])}。"
    elif metric == "bpo":
        explanation = "仅计外包人力，不含众测。"
    elif metric == "fee_gap":
        explanation = f"外包账单 {price(current['billed'])} 减去 BPO 总账 {price(current['external'])}（人力与众测）。"
    elif metric == "execution":
        explanation = (
            f"当月总成本 {price(current['total'])} ÷ 同月年初预算 {price(current['base'])}。"
        )
    elif metric in ("gap", "remaining", "budget"):
        explanation = f"同月实际 {price(current['total'])}，{PLANS[current['plan']]} {price(current['budget'])}。"
        gap = current["gap"]
        if gap is not None:
            over = (
                f"高于计划 {price(gap)}"
                if gap > 0
                else f"低于计划 {price(-gap)}"
                if gap < 0
                else "正好符合计划"
            )
            explanation += over + "。"
        else:
            explanation += shortfall(current, "gap")
    elif metric == "total":
        explanation = (
            "、".join(
                f"{METRICS[k]} {price(current[k])}" for k in ("bpo", "inside", "machine", "crowd")
            )
            + "。"
        )
    elif metric in ("fte", "hc"):
        goal = current[metric + "_goal"]
        if goal is not None:
            explanation = f"目标 {fmt(metric, goal)}，差额 {fmt(metric, n - goal, True)}。"
    p = prior[metric]
    mom = compare_text(metric, n, p)
    if prior["count"] and not result["comparable"]:
        mom = "相邻月份的项目集合不同，暂不比较汇总值。"
    if (
        metric in ("budget", "gap", "remaining")
        and prior["count"]
        and current["plan"] != prior["plan"]
    ):
        mom = f"相邻月份基准不同，上月采用 {PLANS[prior['plan']]}，不作跨版本归因。"
    return f"{METRICS[metric]} {fmt(metric, n)}。{explanation}\n{mom}"


def rank_projects(result, ctx):
    metric, sort = ctx["metric"], ctx["rank"]
    delta = sort in CHANGES
    rate = sort in ("increase_rate", "decrease_rate")
    items = []
    unavailable = 0
    for row in result["projects"]:
        now = row[metric]
        before = row["prior"][metric] if delta else None
        if (
            now is None
            or (delta and before is None)
            or (rate and before <= 0)
            or delta
            and metric in ("gap", "budget", "remaining")
            and row["prior"]["plan"] != row["plan"]
        ):
            unavailable += 1
            continue
        v = now - before if delta else now
        if rate:
            v = v / before
        if (sort in ("growth", "over", "least_over", "increase_rate") and v <= 0) or (
            sort in ("decline", "decrease_rate") and v >= 0
        ):
            continue
        items.append((v, row["name"]))
    suffix = f"另有 {unavailable} 个项目缺可比数据，未入榜。" if unavailable else ""
    if not items:
        return "当前范围没有符合条件的可比项目。" + suffix
    items.sort(
        key=lambda t: t[0], reverse=sort not in ("lowest", "least_over", "decline", "decrease_rate")
    )
    tied = [name for n, name in items if n == items[0][0]]
    ctx["winner"] = tied[0] if len(tied) == 1 else ""
    label = {
        "growth": "环比增加额",
        "decline": "环比减少额",
        "highest": "最高值",
        "lowest": "最低值",
        "over": "超计划金额",
        "least_over": "超计划金额从低到高",
        "increase_rate": "环比涨幅",
        "decrease_rate": "环比跌幅",
    }[sort]
    text = f"{METRICS[metric]} · {label}排名"
    if sort in ("over", "least_over"):
        text += f"（{PLANS[result['current']['plan']]}）"
    if len(tied) > 1:
        text += f" · {len(tied)} 项并列首位"
    if ctx["project"]:
        text += " · 限当前项目"
    if ctx.get("listing") and len(items) > 1:
        ctx["multiple"] = True
    if ctx.get("multiple") or len(tied) > 1:
        ctx["candidates"] = [name for _, name in items[:6]] if ctx.get("multiple") else tied[:6]
    for i, (n, name) in enumerate(items if ctx.get("listing") else items[:3], 1):
        amount = (
            f"{100 * n:+.1f} 个百分点" if metric == "execution" and delta else fmt(metric, n, delta)
        )
        if rate:
            amount = f"{n:+.1%}"
        text += f"\n{i}. {name}　{amount}"
    bridge = result["bridge"]
    if (
        bridge
        and metric == "gap"
        and sort == "over"
        and len(result["projects"]) > 1
        and len(tied) == 1
    ):
        text += f"\n除{bridge['largest']}外的项目净偏差 {price(bridge['others'], True)}，合计偏差 {price(bridge['net'], True)}。"
    return text + ("\n" + suffix if suffix else "")


def missing_text(result):
    fields = {
        "machine": "机器费用",
        "billed": "外包账单",
        result["current"]["plan"]: PLANS[result["current"]["plan"]],
        "output": "有效产出",
        "seconds": "AHT",
    }
    gaps = []
    if result["current"]["missing_rows"]:
        gaps.append(coverage_message(result["current"]))
    for project in result["projects"]:
        row = project["row"]
        missing = [
            name
            for field, name in fields.items()
            if row[field] is None
            and not (project["name"] == "共享资源" and field in ("output", "seconds"))
        ]
        if missing:
            gaps.append(f"{project['name']}缺少{'、'.join(missing)}")
    if gaps:
        if result["current"]["missing_rows"]:
            return "\n".join(gaps[:10])
        return (
            f"发现 {len(gaps)} 个项目有缺口，未知值未计为零。\n"
            + "\n".join(gaps[:10])
            + ("\n仅列前 10 个项目。" if len(gaps) > 10 else "")
        )
    return "所选记录的机器费用、外包账单、当前计划、产出与 AHT 均无缺口。共享资源无需产出与 AHT。"


def alerts_text(result, reviews, metric=None):
    items = result["alerts"]
    if not items:
        return "当前范围未触发规则。缺少必要数据时，相应规则不做判断。"
    target = "total" if metric in ("gap", "remaining", "execution", "budget") else metric
    items = sorted(items, key=lambda a: a["metric"] != target)
    lines = [
        f"共 {len(items)} 条异常信号，按项目分别核实。规则命中仅提供候选线索，未确认的原因需复核。"
    ]
    for item in items[:5]:
        review = reviews.get(item["key"], {})
        status = review.get("status", "pending")
        label = workflow.STATUS.get(status, workflow.STATUS["pending"])
        delta = fmt(item["metric"], item["delta"], True)
        percent = f"（{item['rate']:+.1%}）" if item["rate"] is not None else "（零基准）"
        lines.append(f"{item['project']} · {item['title']} · {label}，相对{item['basis']} {delta}{percent}。")
        if status in ("confirmed", "active", "closed"):
            tags = "、".join(review.get("tags", []))
            if tags:
                lines.append(f"人工归因（{label}）· {tags}。")
            if metric and review.get("evidence"):
                lines.append("核查证据 · " + review["evidence"][:150])
        if metric and status in ("excluded", "data") and review.get("note"):
            lines.append("核查记录 · " + review["note"][:150])
        if metric and status == "pending":
            lines.append(item["hint"])
    if len(items) > 5:
        lines.append("这里只列前 5 条。请在异常页查看全部记录。")
    return "\n".join(lines)


def explain(result, metric, reviews):
    cur, prev = result["current"], result["prior"]
    lines = [arithmetic(result, metric)]
    if metric in ("gap", "remaining", "total", "budget") and cur["gap"] is not None:
        lines.append(
            f"同月实际减计划 · 内部人力 {price(cur['inside_gap'], True)}，其余三类合计 {price(cur['other_gap'], True)}。计划缺少更细的分项。"
        )
    if result["comparable"] and cur[metric] is not None and prev[metric] is not None:
        if metric in ("cph", "cpc"):
            a, b = ("bpo", "fte") if metric == "cph" else ("total", "output")
            # Fix the old denominator first. Assign the rounding residual to
            # the second step so contributions add up exactly to the displayed change.
            effect = analytics.unit(cur[a] - prev[a], prev[b])
            residual = cur[metric] - prev[metric] - effect
            lines.append(
                f"先固定上月{METRICS[b]}，{METRICS[a]}变化贡献 {fmt(metric, effect, True)}。"
                f"再换成本月{METRICS[b]}，分母变化贡献 {fmt(metric, residual, True)}（含尾差）。"
            )
        elif (
            metric in ("total", "gap", "remaining", "external", "bpo")
            and cur["total"] is not None
            and prev["total"] is not None
        ):
            keys = (
                ("bpo",)
                if metric == "bpo"
                else ("bpo", "crowd")
                if metric == "external"
                else ("bpo", "crowd", "inside", "machine")
            )
            pieces = [f"{METRICS[k]} {price(cur[k] - prev[k], True)}" for k in keys]
            lines.append("成本分项环比 · " + "，".join(pieces) + "。")
            if metric in ("gap", "remaining"):
                lines.append("月间变动和同月超支采用不同基准。分项环比仅供核查。")
    lines.append(alerts_text(result, reviews, metric))
    if len(result["projects"]) == 1:
        event = result["projects"][0]["row"]["event"]
        if event:
            lines.append("当月业务记录（仅供核查）· " + event)
    return "\n".join(lines)


def answer(rows, question, context, reviews, roster=None):
    """Interpret a short question against the loaded snapshot. Mutate no inputs."""
    if not isinstance(question, str) or not question.strip() or len(question) > 1000:
        raise ValueError("请提供 1 至 1000 字的问题。")
    try:
        ctx = parse(rows, question, context)
    except Clarify as err:
        prior = scope(rows, context)
        for key, valid in (
            ("metric", tuple(METRICS)),
            ("intent", INTENTS),
            ("rank", RANKS),
            ("winner", analytics.options(rows)["project"]),
        ):
            if context.get(key) in valid:
                prior[key] = context[key]
        for key in ("listing", "multiple"):
            if context.get(key) is True:
                prior[key] = True
        prior.setdefault("metric", "total")
        if isinstance(err, NeedProject):
            prior = err.context
        elif context.get("pending_project") is True:
            prior["pending_project"] = True
            prior["candidates"] = context.get("candidates", [])
        elif prior.get("multiple"):
            prior["candidates"] = context.get("candidates", [])
        choices = prior.get("candidates") if prior.get("pending_project") else None
        if not isinstance(choices, list) or not all(isinstance(name, str) for name in choices):
            choices = None
        return dict(
            text=str(err),
            context=prior,
            refs=[],
            suggestions=choices if isinstance(choices, list) and choices else DEFAULTS.copy(),
            title="需要补充范围",
            clarification=True,
        )
    result = analytics.report(rows, ctx, roster)
    q = result["q"]
    intent, metric = ctx["intent"], ctx["metric"]
    scope_title = " · ".join(q[k] for k in DIMENSIONS if q[k]) or "全部项目"
    title = f"{q['month']} · {scope_title}"
    suggestions = ["为什么？", "上月呢？", "有哪些异常？"]
    incomplete = bool(result["current"]["missing_rows"])
    if not result["current"]["count"] and not incomplete:
        return dict(
            text="这个月份和范围没有记录。请切换月份或重置筛选。",
            context=ctx,
            refs=[],
            suggestions=["上月呢？", "重置筛选"],
            title=title,
            clarification=False,
        )
    if incomplete and intent not in ("alerts", "missing"):
        text = coverage_message(result["current"])
        suggestions = ["有哪些缺口？", "上月呢？", "有哪些异常？"]
    elif intent == "missing":
        text = missing_text(result)
        suggestions = ["上月呢？", "总成本是多少？", "有哪些异常？"]
    elif intent == "alerts":
        text = alerts_text(result, reviews)
        if incomplete:
            text = coverage_message(result["current"]) + "\n" + text
        suggestions = ["为什么？", "有哪些缺口？", "上月呢？"]
    elif intent == "ranking":
        text = rank_projects(result, ctx)
        if ctx.get("winner") and not ctx.get("multiple"):
            suggestions = ["为什么？", "它的 CPH 呢？", "全部项目的 CPH 呢？"]
        elif ctx.get("candidates"):
            suggestions = ["它的 CPH 呢？", "全部项目的 CPH 呢？", "上月呢？"]
        else:
            suggestions = ["全部项目的 CPH 呢？", "上月呢？", "有哪些异常？"]
    elif intent == "why":
        text = explain(result, metric, reviews)
        suggestions = ["上月呢？", "只看机器呢？", "有哪些缺口？"]
    else:
        text = arithmetic(result, metric)
    if intent in ("value", "why") and result["current"][metric] is None:
        suggestions = ["有哪些缺口？", "上月呢？", "重置筛选"]
    refs = [row["id"] for row in analytics.select(rows, q)]
    if incomplete:
        previous_rows = analytics.select(rows, {**q, "month": analytics.previous(q["month"])})
        refs.extend(r["id"] for r in previous_rows if r["project"] in result["current"]["missing_rows"])
    elif intent != "missing" and (intent != "ranking" or ctx["rank"] in CHANGES):
        refs.extend(
            row["id"]
            for row in analytics.select(rows, {**q, "month": analytics.previous(q["month"])})
        )
    if len(refs) > 100:
        text += (
            f"\n所选范围涉及 {len(refs)} 条记录。这里只列前 100 条，请缩小范围或导出底表查看全部。"
        )
        refs = refs[:100]
    return dict(
        text=text, context=ctx, refs=refs, suggestions=suggestions, title=title, clarification=False
    )
