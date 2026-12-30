"""Fictional monthly ledgers and strict, deterministic snapshot import/export.

Application money is integer USD cents. Only the CSV boundary uses dollar strings.
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from decimal import Decimal

DIMENSIONS = ("project", "line", "owner", "vendor", "language")
MONEY = (
    "bpo",
    "inside",
    "machine",
    "crowd",
    "base",
    "base_inside",
    "r1",
    "r1_inside",
    "r2",
    "r2_inside",
    "billed",
)
COUNTS = ("hc", "hc_goal", "output")
FRACTIONS = ("fte", "fte_goal", "seconds", "seconds_goal")
OPTIONAL = {"machine", "billed", "output", "seconds", "r1", "r1_inside", "r2", "r2_inside"}
FIELDS = (
    "id",
    "month",
    *DIMENSIONS,
    *MONEY[:-1],
    "fte",
    "fte_goal",
    "hc",
    "hc_goal",
    "output",
    "seconds",
    "seconds_goal",
    "billed",
    "event",
)
HEADER = list(FIELDS)
MAX_ROWS = 2000
SHARED = "共享资源"

# Reference month, in whole USD, before applying seasonal factors.
# fmt: off
_PROJECTS = (
    # project, line, owner, vendor, language
    #   bpo, inside, machine, crowd, r2, r2_inside, base, fte, hc, output, seconds
    ("海风字幕", "内容本地化", "小舟", "青柚", "英语",
     30000, 16900, 2100, 1000, 50000, 18500, 52000, 15, 8, 91000, 82),
    ("灯塔图文", "内容本地化", "绵雨", "杉木", "日语",
     19200, 14800, 1900, 1300, 39700, 15000, 41000, 10, 6, 75200, 65),
    ("晨星配音", "语音服务", "星露", "青柚", "法语",
     21000, 18100, 2300, 1800, 45100, 18500, 44000, 11, 8, 46100, 127),
    ("橙光听写", "语音服务", "知夏", "银杏", "英语",
     13000, 10300, 0, 400, 24900, 10500, 26000, 7, 4, 62100, 79),
    ("松林识图", "视觉标注", "白砂", "杉木", "德语",
     18200, 11300, 8100, 1500, 41300, 12000, 43000, 9.5, 5, 231000, 24),
    ("晴川标框", "视觉标注", "白砂", "青柚", "日语",
     14500, 11100, 5700, 700, 34000, 11500, 33000, 8, 5, 118000, 38),
    ("蓝湾译审", "内容本地化", "小舟", "银杏", "西班牙语",
     10800, 8500, 3700, 1100, 25300, 8700, 26500, 5.5, 4, 47100, 73),
    ("麦田录音", "语音服务", "星露", "杉木", "葡萄牙语",
     17000, 10000, 2500, 700, 31000, 10300, 33000, 9, 5, 52200, 89),
)
# fmt: on

# A complete year with two consecutive months deliberately easy to reconcile.
_LOAD = (83, 85, 87, 91, 92, 96, 95, 98, 100, 100, 103, 106)


def _project(month, number, spec):
    (
        name,
        line,
        owner,
        vendor,
        language,
        labor,
        inside,
        machine,
        crowd,
        plan,
        part,
        base,
        fte,
        hc,
        units,
        aht,
    ) = spec
    scale = _LOAD[month - 1]
    drift = 0 if month in (9, 10) else (month * number + 1) % 5 - 2
    # Whole dollars times a percentage gives cents without a float conversion.
    row = dict(
        id=f"2026{month:02d}-P{number:02d}",
        month=f"2026-{month:02d}",
        project=name,
        line=line,
        owner=owner,
        vendor=vendor,
        language=language,
        bpo=labor * (scale + drift),
        inside=inside * scale,
        machine=machine * scale,
        crowd=crowd * scale,
        base=base * scale,
        base_inside=part * scale,
        r1=plan * (scale + 2) if month >= 4 else None,
        r1_inside=part * (scale + 1) if month >= 4 else None,
        r2=plan * scale if month >= 8 else None,
        r2_inside=part * scale if month >= 8 else None,
        fte=round(fte * scale / 100, 2),
        fte_goal=round((fte + 0.5) * scale / 100, 2),
        hc=hc,
        hc_goal=hc,
        output=units * (scale - drift) // 100,
        seconds=float(aht + drift),
        seconds_goal=float(aht - 2),
        event="",
    )
    if month == 10 and number == 1:
        row.update(
            bpo=3600000,
            inside=1900000,
            machine=700000,
            crowd=300000,
            output=98200,
            seconds=96.0,
            event="本月增加了两场夜间直播，字幕团队另开了加急队列。加急工时及计价单尚未核对。",
        )
    if month == 10 and number == 3:
        row.update(
            inside=2350000,
            hc=11,
            event="排班表新增三名配音复核员。调岗生效日及费用归属仍待负责人确认。",
        )
    if month == 10 and number == 4:
        row["event"] = "听写服务使用共享计算池，本项目独立机器账单已确认为零。"
    if month == 11 and number == 5:
        row.update(machine=None, event="图像批处理的机器账单尚未送达。")
    if month == 11 and number == 8:
        row.update(r2=None, r2_inside=None, event="第二版滚动预测缺少该月分项。")
    if month == 6 and number == 6:
        row.update(output=None, seconds=None, event="该月新旧采集表切换，产出与处理时长待复核。")
    row["billed"] = row["bpo"] + row["crowd"]
    if month == 10 and number == 2:
        row.update(billed=row["billed"] + 35000, event="结算单多列一笔服务调整费，需核对适用账期。")
    if month == 11 and number == 4:
        row.update(billed=None, event="尚未收到供应商月结单，外包成本底表已登记。")
    if month == 12 and number == 7:
        row.update(
            machine=None, billed=None, event="月末尚未关账，机器账单与供应商结算单均待回传。"
        )
    return row


def _shared(month):
    scale = _LOAD[month - 1]
    return dict(
        id=f"2026{month:02d}-S01",
        month=f"2026-{month:02d}",
        project=SHARED,
        line="共享服务",
        owner="公共组",
        vendor="不适用",
        language="不适用",
        bpo=0,
        inside=0,
        machine=9000 * scale,
        crowd=0,
        base=9400 * scale,
        base_inside=0,
        r1=9500 * scale if month >= 4 else None,
        r1_inside=0 if month >= 4 else None,
        r2=9300 * scale if month >= 8 else None,
        r2_inside=0 if month >= 8 else None,
        fte=0.0,
        fte_goal=0.0,
        hc=0,
        hc_goal=0,
        output=None,
        seconds=None,
        seconds_goal=0.0,
        billed=0,
        event="共享计算池单独登记，未分摊到业务项目。",
    )


def seeds():
    """Return fresh records in the same canonical order as an imported snapshot."""
    rows = []
    for month in range(1, 13):
        rows.extend(_project(month, n, spec) for n, spec in enumerate(_PROJECTS, 1))
        rows.append(_shared(month))
    return rows


def _formula(value):
    return unicodedata.normalize("NFKC", value).lstrip().startswith(("=", "+", "-", "@"))


def _text(raw, name, limit):
    value = raw.strip()
    if not value and name != "event":
        raise ValueError(f"{name} 不能为空。")
    if len(value) > limit or any(
        unicodedata.category(c) in ("Cc", "Cf", "Cs", "Zl", "Zp") for c in raw
    ):
        raise ValueError(f"{name} 须为不超过 {limit} 字的单行文本。")
    if _formula(value):
        raise ValueError(f"{name} 不接受以公式符号开头的内容。")
    return value


def _number(raw, key):
    value = raw.strip()
    if not value and key in OPTIONAL:
        return None
    if key in COUNTS:
        if not re.fullmatch(r"[0-9]{1,9}", value):
            raise ValueError(f"{key} 须为非负整数，整数部分不超过九位。")
        return int(value)
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?", value):
        raise ValueError(f"{key} 须为非负数，整数部分最多八位，最多两位小数。")
    if key in MONEY:
        return int(Decimal(value) * 100)
    return float(value)


def _read(raw):
    row = {
        name: _text(raw[name], name, 240 if name == "event" else 48)
        for name in ("id", "month", *DIMENSIONS, "event")
    }
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", row["id"]):
        raise ValueError("id 只接受英文字母、数字、横线、下划线，首位为字母或数字。")
    if not re.fullmatch(r"[1-9][0-9]{3}-(?:0[1-9]|1[0-2])", row["month"]):
        raise ValueError("month 须为有效年月 YYYY-MM。")
    for col in MONEY + COUNTS + FRACTIONS:
        row[col] = _number(raw[col], col)
    for name in ("base", "r1", "r2"):
        total, inside = row[name], row[name + "_inside"]
        if (total is None) != (inside is None):
            raise ValueError(f"{name} 总额和内部预算须同时填写或同时留空。")
        if total is not None and inside > total:
            raise ValueError(f"{name}_inside 不得大于 {name}。")
    if row["project"] == SHARED:
        if (
            any(
                row[k] != 0
                for k in (
                    "bpo",
                    "inside",
                    "crowd",
                    "base_inside",
                    "fte",
                    "fte_goal",
                    "hc",
                    "hc_goal",
                    "seconds_goal",
                    "billed",
                )
            )
            or any(row[k] not in (None, 0) for k in ("r1_inside", "r2_inside"))
            or row["output"] is not None
            or row["seconds"] is not None
        ):
            raise ValueError(
                "共享资源仅用于机器成本及其预算，人员和其他费用须为零，产出和时长留空。"
            )
    return {k: row[k] for k in FIELDS}


def parse_csv(text):
    """Validate the entire book before returning any data to the caller."""
    if not isinstance(text, str) or not text.strip() or len(text) > 3000000:
        raise ValueError("请提供非空 CSV，最多 300 万字符。")
    reader = csv.reader(io.StringIO(text.removeprefix("\ufeff"), newline=""), strict=True)
    seen, slots, dimensions = {}, {}, {}
    try:
        if next(reader, None) != HEADER:
            raise ValueError("请使用下载模板的原始表头和顺序。")
        for n, values in enumerate(reader, 1):
            if n > MAX_ROWS:
                raise ValueError(f"一次最多 {MAX_ROWS} 行。")
            if not values:
                continue
            if len(values) != len(FIELDS):
                raise ValueError("字段数与模板不符。")
            row = _read(dict(zip(FIELDS, values)))
            key = row["id"]
            if key in seen:
                if seen[key] != row:
                    raise ValueError("相同 id 的记录内容不一致。")
                continue
            slot = (row["project"], row["month"])
            if slot in slots:
                raise ValueError("同一项目每月仅允许一条记录。")
            attrs = tuple(row[k] for k in DIMENSIONS[1:])
            if dimensions.setdefault(row["project"], attrs) != attrs:
                raise ValueError("同一项目的业务线、负责人、供应商和语种须保持一致。")
            slots[slot] = key
            seen[key] = row
    except (csv.Error, ValueError) as exc:
        raise ValueError(f"CSV 第 {reader.line_num} 行异常。{exc}") from None
    if not seen:
        raise ValueError("没有可导入的数据。")
    return [seen[key] for key in sorted(seen)]


def _format(key, value):
    if value is None:
        return ""
    if key in MONEY:
        return f"{Decimal(value) / 100:.2f}"
    if key in FRACTIONS:
        return f"{value:.2f}"
    text = str(value)
    return "'" + text if _formula(text) else text


def csv_text(rows):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(HEADER)
    for row in rows:
        writer.writerow([_format(k, row[k]) for k in FIELDS])
    return out.getvalue()


def template():
    """A compact, complete two-month book for testing the snapshot switch."""
    return csv_text(
        row
        for row in seeds()
        if row["project"] in ("海风字幕", "晨星配音") and row["month"] in ("2026-09", "2026-10")
    )


def parse_roster(text, rows):
    """Per-month expected names. Omitted months retain the continuity check."""
    if not isinstance(text, str) or not 0 < len(text) <= 300000:
        raise ValueError("应报名单不是有效的 CSV。")
    reader = csv.reader(io.StringIO(text.removeprefix("\ufeff"), newline=""), strict=True)
    expected = {}
    try:
        if next(reader, None) != ["month", "project"]:
            raise ValueError("应报名单表头须为 month,project。")
        for n, fields in enumerate(reader, 1):
            if len(fields) != 2 or n > MAX_ROWS:
                raise ValueError("应报名单须为两列，最多 2000 行。")
            month, name = fields[0].strip(), _text(fields[1], "project", 48)
            if not re.fullmatch(r"[1-9][0-9]{3}-(?:0[1-9]|1[0-2])", month):
                raise ValueError("month 须为有效年月 YYYY-MM。")
            if name in expected.setdefault(month, set()):
                raise ValueError("应报名单含重复的项目月份。")
            expected[month].add(name)
    except csv.Error as exc:
        raise ValueError("应报名单不是有效的 CSV。") from exc
    if not expected or any(r["month"] in expected and r["project"] not in expected[r["month"]] for r in rows):
        raise ValueError("应报名单须包含所列月份全部已到项目及共享资源。")
    return {k: sorted(v) for k, v in expected.items()}
