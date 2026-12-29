"""An alert is a prompt to investigate. A human records the attribution."""

from datetime import date
from . import analytics

STATUS = {
    "pending": "待核实",
    "confirmed": "已确认",
    "excluded": "已排除",
    "data": "数据问题",
    "active": "行动中",
    "closed": "已关闭",
}
NEXT = {
    "pending": ["pending", "confirmed", "excluded", "data"],
    "confirmed": ["confirmed", "active", "pending", "excluded", "data"],
    "active": ["active", "closed", "pending", "confirmed", "data"],
    "data": ["data", "pending", "excluded", "confirmed"],
    "excluded": ["excluded", "pending"],
    "closed": ["closed", "pending"],
}
TAGS = [
    "需求增量",
    "需求减少",
    "单价变动",
    "临时支援",
    "班次调整",
    "编制变化",
    "账期错位",
    "一次性采购",
    "其他",
]
FIELDS = {
    "note": "核查说明",
    "evidence": "证据",
    "owner": "跟进人",
    "action": "行动计划",
    "followup": "复盘结论",
    "due": "截止日期",
}


def validate(rows, payload, old):
    key = payload.get("key")
    if not isinstance(key, str) or key.count(":") < 2:
        raise ValueError("无效的异常编号。")
    rid, code, version = key.rsplit(":", 2)
    row = next((r for r in rows if r["id"] == rid), None)
    if not row or payload.get("code", code) != code:
        raise ValueError("找不到该异常的底表记录。")
    q = dict(
        project=row["project"], month=row["month"], plan="auto" if version == "mom" else version
    )
    if not any(a["key"] == key for a in analytics.report(rows, q)["alerts"]):
        raise ValueError("当前账本未命中该规则。")
    status = payload.get("status")
    if status not in NEXT[old["status"] if old else "pending"]:
        raise ValueError("状态变更无效。请先确认归因，记录行动后再关闭。")
    tags = payload.get("tags", [])
    if (
        not isinstance(tags, list)
        or len(tags) > len(TAGS)
        or any(v not in TAGS for v in tags)
        or len(set(tags)) != len(tags)
    ):
        raise ValueError("请使用列表中的归因标签，每项只能选一次。")
    amount = payload.get("amount")
    if amount is not None and (type(amount) is not int or abs(amount) > 10**12):
        raise ValueError("影响金额须为整数美分，且不超过 100 亿美元。")
    result = dict(key=key, status=status, code=code, tags=tags, amount=amount)
    required = {"note"}
    if status in ("confirmed", "active", "closed"):
        if not tags:
            raise ValueError("确认归因需要至少一个原因标签。")
        required.add("evidence")
    if status in ("active", "closed"):
        required.update(["owner", "due", "action"])
    if status == "closed":
        required.add("followup")
    for k, label in FIELDS.items():
        value = payload.get(k, "")
        limit = 60 if k == "owner" else 800
        if (
            not isinstance(value, str)
            or len(value) > limit
            or any(ord(c) < 32 and c not in "\n\r\t" for c in value)
        ):
            raise ValueError(f"{label}应为 {limit} 字内的文本。")
        value = value.strip()
        if k in required and not value:
            raise ValueError(f"请填写{label}。")
        if value and k == "due":
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except ValueError:
                raise ValueError("请使用有效的截止日期 YYYY-MM-DD。") from None
        result[k] = value
    return result
