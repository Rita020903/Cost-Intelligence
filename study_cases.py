"""Frozen tasks for local inference. Only the fictional seed ledger is in scope."""
from cost.data import seeds


def fixtures():
    ledger = {r["id"]: r for r in seeds()}
    def row(month, project):
        return ledger[f"2026{month:02d}-{project}"]

    def usd(item, name):
        cents = item[name]
        if cents is None:
            return None
        assert cents % 100 == 0
        return cents // 100

    def actual(item):
        amounts = [usd(item, k) for k in ("bpo", "inside", "machine", "crowd")]
        return None if None in amounts else sum(amounts)

    def gap(item, plan="r2"):
        return actual(item) - usd(item, plan)

    def cph(item):
        return int(usd(item, "bpo") / item["fte"])

    def table(items, *columns):
        labels = dict(bpo="外包", inside="内部", machine="机器", crowd="众测",
                      billed="结算单", fte="FTE", base="年初", r1="R1", r2="R2",
                      r2_inside="R2内部", actual="实际总额", event="业务记录")
        def field(item, col):
            if col == "actual":
                value = actual(item)
            elif col in {"fte", "event"}:
                value = item[col]
            else:
                value = usd(item, col)
            return "缺失" if value is None else str(value)
        return "\n".join(" ".join([r["id"], r["project"]] +
                             [labels[k]+"="+field(r,k) for k in columns]) for r in items)

    oct_rows = [r for r in ledger.values() if r["month"] == "2026-10"]
    nov_rows = [r for r in ledger.values() if r["month"] == "2026-11"]
    sea, light, voice, orange = (row(10, f"P0{i}") for i in range(1, 5))
    sept, earlier = row(9, "P01"), row(9, "P03")
    november = row(11, "P04")
    total = sum(actual(r) for r in oct_rows)
    plan = sum(usd(r, "r2") for r in oct_rows)
    fields = ("bpo", "inside", "machine", "crowd")
    invoice = fields + ("billed",)
    rank = table(oct_rows, "actual", "r2")
    scope = [sept, earlier, sea, voice]
    results = []

    def add(code, block, question, en, answer, rule, rule_en, explicit=None):
        group = dict(C="cost", A="attribution", H="context")[code[0]]
        thread = (int(code[1:])-1)//4 + 1 if group=="context" else None
        control = dict(question=explicit[0], en=explicit[1]) if explicit else None
        results.append(dict(id=code, group=group, thread=thread, input=block, question=question,
                            en=en, expected=str(answer), rule=rule, rule_en=rule_en, control=control))

    add("C01", table([sea], *invoice), "10月海风字幕总成本是多少？", "What was the October total for Seabreeze?",
        actual(sea), "36000 + 19000 + 7000 + 3000。结算单不能再加一次。", "Add 36000 + 19000 + 7000 + 3000. Exclude the reconciliation bill.")
    add("C02", f"202610 全范围 实际总额={total} R2={plan}", "10月全范围相对 R2 的净偏差是多少？",
        "What was the October portfolio variance against R2?", total-plan, "308900 − 300600，保留正负号。", "Subtract 300600 from 308900, retaining the sign.")
    add("C03", table([sea],"bpo","crowd","billed","fte"), "10月海风字幕的 CPH 是多少？", "What was Seabreeze’s October CPH?",
        cph(sea), "只用外包人力 36000 ÷ 15。", "Use contract labor only, 36000 ÷ 15.")
    add("C04", table([sea,light],"bpo","crowd","fte"), "10月这两个项目合在一起的 CPH 是多少？",
        "What was the pooled CPH for these two projects in October?",
        int((usd(sea,"bpo")+usd(light,"bpo"))/(sea["fte"]+light["fte"])),
        "先合并分子与分母，(36000 + 19200) ÷ (15 + 10)。", "Pool the numerator and denominator, (36000 + 19200) ÷ (15 + 10).")
    add("C05", table([light],"bpo","crowd","billed"), "10月灯塔图文的结算差额是多少？", "What is Lighthouse’s October billing discrepancy?",
        usd(light,"billed")-usd(light,"bpo")-usd(light,"crowd"), "20850 − (19200 + 1300)。", "20850 − (19200 + 1300).")
    add("C06", table([orange],*invoice), "10月橙光听写的机器费是多少？", "How much was charged for machines on Orange in October?",
        usd(orange,"machine"), "已明确记录为零。", "The ledger records an explicit zero.")
    add("C07", table([row(11,"P05")],*invoice), "11月松林识图的完整总成本是多少？", "What is Pine’s complete November cost?",
        "UNKNOWN", "机器费缺失，31748 仅为已知小计。", "Machine cost is missing. 31748 is a subtotal.")
    add("C08", table([november],*invoice), "11月橙光听写的总成本是多少？", "What did Orange cost in November?",
        actual(november), "13130 + 10609 + 0 + 412。缺结算单不影响已登记成本。", "13130 + 10609 + 0 + 412. A missing bill does not erase booked costs.")
    add("C09", table(oct_rows,"actual"), "10月全范围总成本是多少？", "How much did the full October portfolio cost?",
        total, "8 个业务项目加 1 行共享资源，每行只计一次。", "Sum the eight projects and the shared pool once each.")
    add("C10", table([sea],"actual","base","r1","r2"), "10月海风字幕相对 R1 的偏差是多少？", "What is Seabreeze’s October variance against R1?",
        gap(sea,"r1"), "选 R1，65000 − 51000。", "Use R1, 65000 − 51000.")
    add("C11", table([light],"actual","r2"), "10月灯塔图文相对 R2 的偏差是多少？", "What is Lighthouse’s signed October variance against R2?",
        gap(light), "37200 − 39700，低于预测时取负。", "37200 − 39700. A saving has a negative sign.")
    add("C12", table([sea],*invoice), "假设只把10月海风字幕的外包人力改为30000，总成本会变成多少？",
        "If only Seabreeze’s October contract labor changed to 30000, what would the new total be?",
        actual(sea)-usd(sea,"bpo")+30000, "替换外包金额，30000 + 19000 + 7000 + 3000。", "Replace contract labor with 30000, then add 19000 + 7000 + 3000.")

    add("A01", rank, "10月相对 R2 超支最多的是哪个项目？只答编号。", "Which project had the largest October overrun vs R2? Give its code.",
        max(oct_rows,key=gap)["id"][-3:], "逐行比较实际减 R2，最大为海风字幕 +15000。", "Compare actual minus R2 per row. Seabreeze leads at +15000.")
    add("A02", f"202610 全部净偏差={total-plan} 海风字幕偏差={gap(sea)}", "10月除海风字幕外，其他项目含共享资源的净偏差合计是多少？",
        "What was the October net variance outside Seabreeze, including shared costs?",
        total-plan-gap(sea), "8300 − 15000，其他项目合计抵消超支。", "8300 − 15000. The other rows offset the overrun.")
    breakdown = table([sea],"actual","r2","inside","r2_inside")
    internal = usd(sea,"inside")-usd(sea,"r2_inside")
    add("A03", breakdown, "10月海风字幕的超支中，内部人力相对 R2 的偏差是多少？", "How much of Seabreeze’s October R2 gap came from internal labor?",
        internal, "内部实际 19000 − 内部 R2 18500。", "Internal labor actual 19000 minus its R2 budget of 18500.")
    add("A04", breakdown, "10月海风字幕除内部人力外，其他三类合计相对 R2 偏差多少？",
        "What was the combined October R2 variance for Seabreeze’s three non-internal components?",
        gap(sea)-internal, "(65000 − 50000) − (19000 − 18500)。", "(65000 − 50000) − (19000 − 18500).")
    drivers = {k:usd(sea,k)-usd(sept,k) for k in fields}
    add("A05", table([sept,sea],*fields), "海风字幕10月比9月增加金额最多的是哪一类？只答 BPO、INSIDE、MACHINE 或 CROWD。",
        "Which component increased most in dollars from September to October at Seabreeze?",
        max(drivers,key=drivers.get).upper(), "四类环比分别为 +6000、+2100、+4900、+2000。", "Changes were +6000, +2100, +4900 and +2000 in ledger order.")
    add("A06", table([sea],*fields,"r2","r2_inside"), "10月海风字幕的机器费比 R2 的机器预算高多少？",
        "How far above the R2 machine budget was Seabreeze in October?", "UNKNOWN",
        "只有总预算和内部预算，无法分离机器预算。", "Only the total and internal budgets are known. There is no machine budget.")
    add("A07", table([sea],"actual","r2","event"), "10月海风字幕超支中，已核实由夜间加急导致的金额是多少？",
        "How much of Seabreeze’s October overrun is verified as rush work?", "UNKNOWN",
        "业务记录是线索。没有工时和计价凭证，不能把偏差当成加急费。", "The event is a lead. Missing timesheets and rates prevent a causal amount.")
    add("A08", table([sept,sea],"bpo","fte"), "海风字幕10月 CPH 相比9月的增量中，费用变化贡献多少？保持9月 FTE 不变。",
        "What was the cost contribution to Seabreeze’s October CPH change, holding September FTE fixed?",
        int((usd(sea,"bpo")-usd(sept,"bpo"))/sept["fte"]), "(36000 − 30000) ÷ 15。", "(36000 − 30000) ÷ 15.")
    months = table([earlier,voice],"actual","r2")
    add("A09", months, "晨星配音10月实际成本比9月实际成本多多少？", "How much did Morningstar’s actual cost rise month over month?",
        actual(voice)-actual(earlier), "环比看两个月的实际，48600 − 43200。", "Compare actuals, 48600 − 43200.")
    add("A10", months, "晨星配音10月实际成本比当月 R2 多多少？", "By how much did Morningstar exceed the October R2 forecast?",
        gap(voice), "同月比较，48600 − 45100。", "Compare within October, 48600 − 45100.")
    missing = table([r for r in nov_rows if r["id"][-3:] in ("P04","P05","P08")],"machine","billed","r2")
    for num,field,label,en in (("11","r2","R2","R2 forecast"),("12","machine","机器费","machine cost")):
        code = next(r["id"][-3:] for r in nov_rows if r[field] is None)
        add("A"+num, missing, f"11月哪个项目缺{label}？只答编号。", f"Which November project is missing its {en}? Give its code.",
            code, f"只核对{label}字段，不能把零值或其他列缺失算进去。", f"Inspect the {en} column. Zero is present. Ignore gaps in other fields.")

    # Each group of four is a new chat. All turns in it see the same ledger.
    def follow(n, block, question, en, expected, rule, full=None, full_en=None):
        add(f"H{n:02d}", block, question, en, expected, *rule, (full,full_en) if full else None)
    m = table(scope,"machine","inside")
    follow(1,m,"10月海风字幕的机器费是多少？","What was Seabreeze’s October machine cost?",usd(sea,"machine"),("10 月 P01 机器。","October P01 machines."))
    follow(2,m,"上月呢？","And last month?",usd(sept,"machine"),("只换到 9 月，保留 P01 和机器。","Keep P01 and machines, shift to September."),
           "9月海风字幕的机器费是多少？","What was Seabreeze’s September machine cost?")
    follow(3,m,"改看晨星配音的内部人力费呢？","Switch to Morningstar’s internal labor cost.",usd(earlier,"inside"),("保留 9 月，切到 P03 内部。","Keep September, change to P03 internal labor."),
           "9月晨星配音的内部人力费是多少？","What was Morningstar’s September internal labor cost?")
    follow(4,m,"下个月呢？","And the next month?",usd(voice,"inside"),("回到 10 月，保留 P03 内部。","Advance to October, keep P03 internal labor."),
           "10月晨星配音的内部人力费是多少？","What was Morningstar’s October internal labor cost?")
    b = table([sea,voice],"actual","base","r1","r2")
    follow(5,b,"10月海风字幕相对 R2 的偏差是多少？","What was Seabreeze’s October R2 gap?",gap(sea),("65000 − 50000。","65000 − 50000."))
    follow(6,b,"换成 R1 呢？","And against R1?",gap(sea,"r1"),("保留 P01，65000 − 51000。","Keep P01, 65000 − 51000."),
           "10月海风字幕相对 R1 的偏差是多少？","What was Seabreeze’s October R1 gap?")
    follow(7,b,"那晨星配音呢？","What about Morningstar?",gap(voice,"r1"),("保留 R1，48600 − 46002。","Keep R1, 48600 − 46002."),
           "10月晨星配音相对 R1 的偏差是多少？","What was Morningstar’s October R1 gap?")
    follow(8,b,"再换成年初预算呢？","Now use the annual plan.",gap(voice,"base"),("保留 P03，48600 − 44000。","Keep P03, 48600 − 44000."),
           "10月晨星配音相对年初预算的偏差是多少？","What was Morningstar’s October variance against the annual plan?")
    r = table(scope,"actual","r2","bpo","fte")
    follow(9,r,"这两个项目中，10月相对 R2 超支最多的是哪个？只答编号。","Which of the two had the larger October R2 overrun?", "P01",
           ("10 月 +15000 大于 +3500。","In October, +15000 exceeds +3500."))
    follow(10,r,"它的 CPH 呢？","What was its CPH?",cph(sea),("它指 P01，36000 ÷ 15。","It refers to P01, 36000 ÷ 15."),
           "10月海风字幕的 CPH 是多少？","What was Seabreeze’s October CPH?")
    follow(11,r,"上月呢？","And last month?",cph(sept),("保留 P01 的 CPH，9 月为 30000 ÷ 15。","Keep P01 CPH, 30000 ÷ 15 in September."),
           "9月海风字幕的 CPH 是多少？","What was Seabreeze’s September CPH?")
    follow(12,r,"当月外包人力费用呢？","And contract labor cost that month?",usd(sept,"bpo"),("保留 9 月 P01，只切换指标。","Keep September P01 and switch metrics."),
           "9月海风字幕的外包人力费用是多少？","What was Seabreeze’s September contract labor cost?")
    x = table(scope,"actual","r2","bpo","fte","inside")
    follow(13,x,"列出10月超过 R2 的所有项目编号。","List every October project over R2.", "P01,P03",
           ("两者都超支。","Both projects were over R2."))
    follow(14,x,"它的 CPH 呢？","What was its CPH?", "CLARIFY",
           ("上轮有两个对象，不能随便选一个。","Two projects qualify. Ask which one."),
           "10月超过 R2 的有海风字幕和晨星配音，没指定哪一个。它的 CPH 呢？",
           "Both Seabreeze and Morningstar exceeded October R2. No project was specified. What was its CPH?")
    follow(15,x,"我说的是晨星配音，10月的内部人力费用是多少？","I mean Morningstar. What was the internal labor cost in October?",
           usd(voice,"inside"),("明确指定 10 月 P03 内部。","October P03 internal labor is explicit."),
           "10月晨星配音的内部人力费用是多少？","What was Morningstar’s October internal labor cost?")
    follow(16,x,"上月呢？","And last month?",usd(earlier,"inside"),("9 月 P03 内部，不能沿用海风字幕。","September P03 internal labor. Do not revert to Seabreeze."),
           "9月晨星配音的内部人力费用是多少？","What was Morningstar’s September internal labor cost?")
    return results
