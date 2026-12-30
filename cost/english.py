"""Map English cost questions to the same small, auditable grammar as Chinese."""

import re

# Longest phrases first. Unknown words remain for parse() to reject.
VOCABULARY = {
    "海风字幕": "seabreeze subtitles", "灯塔图文": "beacon graphics",
    "晨星配音": "morningstar dubbing", "橙光听写": "amber transcription",
    "松林识图": "pine image recognition", "晴川标框": "river bounding boxes",
    "蓝湾译审": "blue bay translation", "麦田录音": "wheatfield audio",
    "共享资源": "shared resources", "视觉标注": "image labeling", "语音服务": "voice services",
    "内容本地化": "content localization", "共享服务": "shared services", "公共组": "shared team",
    "小舟": "xiaozhou", "绵雨": "mianyu", "星露": "xinglu", "知夏": "zhixia", "白砂": "baisha",
    "青柚": "pomelo", "银杏": "ginkgo", "杉木": "cedar", "英语": "english", "日语": "japanese",
    "法语": "french", "德语": "german", "西班牙语": "spanish", "葡萄牙语": "portuguese",
    "为什么": "why|what happened|explain|causes|cause|reasons|reason",
    "拆解": "break down|breakdown|drivers|driver",
    "证据": "evidence",
    "异常": "alerts|alert|anomalies|anomaly|risks|issues|flags|outliers",
    "缺失": "gaps|missing|incomplete",
    "重置筛选": "clear filters|reset filters|reset|clear all filters",
    "下月": "next month|following month",
    "上月": "last month|previous month|month before",
    "本月": "this month|current month",
    "环比": "mom|month over month|month-on-month|month-over-month|monthly change",
    "全年": "yearly|annually|annual|full year",
    "自动": "auto|automatic|latest forecast",
    "年初预算": "original budget|original plan|initial budget",
    "预算执行率": "budget used|budget utilization|budget usage",
    "预算余额": "balance|budget left|remaining budget|budget remaining|remaining",
    "超预算": "over plan|over budget|overspent|overspend|overruns|overrun|exceeded budget",
    "预算": "budget|plan|planned amount|forecast",
    "偏差": "variance|difference|deviation|gap",
    "总成本": "total costs|total cost|total spend|spend|spent|spending|actuals|actual",
    "成本": "cost|costs|expenses",
    "机器": "compute|computing|machine|machines",
    "众测": "crowd testing|crowdtesting|crowdsourcing",
    "内部": "in-house|in house|internal",
    "外包": "outsourcing|outsourced",
    "人力": "labor|labour|staffing",
    "总账": "ledger", "账单偏差": "invoice variance", "账单": "invoices|invoice|bills|bill",
    "有效产出": "valid output|output", "hc": "headcount", "aht": "average handling time",
    "排名": "rank|ranking|rankings|top three|top 3|top", "哪个": "which",
    "哪些项目": "which projects|what projects|list projects|list the projects|show projects|show the projects",
    "它的": "its|it|that project|this project|the top project",
    "项目": "project|projects", "供应商": "vendor|vendors", "语种": "language|languages",
    "全部": "all", "负责人": "owner|owners", "业务线": "business line|business lines",
    "涨幅": "percentage increase|growth rate", "跌幅": "percentage decrease",
    "增长": "increase|increases|increased|grew|growth|rose|rising|rise|up",
    "下降": "decrease|decreases|decreased|decline|fell|down|drop|dropped",
    "最多": "most|highest|biggest|largest|greatest|maximum",
    "最少": "least|lowest|smallest|minimum",
    "比": "versus|vs|compared to|compared with|compare|against",
    "和": "and",
    "": "what|s|is|was|were|are|do|does|did|about|how|much|many|any|there|my|we|our|"
    "show|list|give|me|tell|please|had|has|have|the|an|a|of|for|from|in|by|on|only|just|"
    "to|with|using|use|switch|i|can|you|change|changed|more|details|this",
}
WORDS = {word: token for token, group in VOCABULARY.items() for word in group.split("|")}
WORD = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(WORDS, key=len, reverse=True))) + r")\b")
MONTHS = {}
for index, month in enumerate("january february march april may june july august september october november december".split(), 1):
    MONTHS[month] = MONTHS[month[:3]] = index
DATE = re.compile(r"\b(" + "|".join(MONTHS) + r")\.?(?:,? (\d{4}))?\b")


def normalize(question, options):
    if not re.search("[A-Za-z]", question):
        return question
    text = " ".join(question.casefold().split()).replace("’", "'")
    # An actual project or vendor name takes precedence over demo aliases and
    # syntax. Keep such names intact for extract_names() and its ambiguity checks.
    names = {v.casefold() for values in options.values() for v in values if re.search("[a-zA-Z]", v)}
    if names:
        matcher = r"\b(?:" + "|".join(map(re.escape, sorted(names, key=len, reverse=True))) + r")\b"
        chunks = re.split("(" + matcher + ")", text)
    else:
        chunks = [text]
    for index in range(0, len(chunks), 2):
        part = DATE.sub(lambda m: (m[2] + "年" if m[2] else "") + str(MONTHS[m[1]]) + "月", chunks[index])
        chunks[index] = WORD.sub(lambda m: WORDS[m[0]], part).replace(".", "。")
    return "".join(chunks)
