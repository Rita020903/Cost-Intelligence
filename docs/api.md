# 本机接口与复核

启动 `python3 run.py` 后访问 [本机工作台](http://127.0.0.1:8771/)。仅监听回环地址。GET 返回 JSON 或带 UTF-8 BOM 的 CSV。POST 使用 `Content-Type: application/json` 和 `X-Cost: 1`，单次请求体最多 4 MiB。金额字段使用整数美分，CSV 使用美元。比例 0.2 代表 20%，缺失值为 null。

## 从看板进入对话

以下示例可以在另一个终端运行，保持服务开启。后续追问的范围由服务端上一轮回答确定。

```python
from json import dumps, load
from urllib.request import Request, urlopen

base = "http://127.0.0.1:8771/api/"
with urlopen(base + "view") as response:
    view = load(response)

state = {"epoch": view["epoch"], "context": view["q"], "turn": 0, "thread": ""}
for question in ("哪个项目超预算最多？", "为什么？", "CPH 呢？", "上月呢？"):
    request = Request(
        base + "ask",
        data=dumps(dict(state, question=question)).encode(),
        headers={"Content-Type": "application/json", "X-Cost": "1"},
    )
    with urlopen(request) as response:
        result = load(response)
    state.update(thread=result["thread"], turn=result["turn"])
    print(result["reply"]["text"], result["reply"]["refs"])
```

| 路径 | 输入与输出 |
| --- | --- |
| GET `/api/view` | 可选 `month`、`plan`、`project`、`line`、`owner`、`vendor`、`language`。返回当前快照标识、筛选项、当月及上月指标、分项、净偏差拆解、年度表与信号。 |
| GET `/api/records` | `ids` 为逗号分隔的行号，最多 100 个。建议带 `epoch` 核对快照。 |
| GET `/api/thread` | `thread` 为对话编号。读取当前启用期间的历史问题、回答、时间与轮次。 |
| GET `/api/export` | `kind` 可为 template 模板、source 全账本、roster 应报名单、ledger 所选月明细、summary 全年逐月表或 alerts 当月规则与最新复核。支持看板范围与 `epoch`。 |
| POST `/api/ask` | 首轮传 `epoch`、`question`、`context` 和 `turn=0`。追问传上次 `thread` 与 `turn`。回应含引用、候选追问、范围与澄清标识。 |
| POST `/api/import` | `epoch`、`name`、`csv` 字符串，可附 `roster` 名单 CSV 字符串。完整校验成功才写入。重复时 `duplicate=true`，保持当前版本。 |
| POST `/api/activate` | `epoch` 和目标 `version`。切换时递增 epoch，重新读取看板。 |
| POST `/api/review` | `epoch`、`key`、`rev`、`status` 与下述复核字段。每次提交完整表单，返回最新修订及历史。 |

`plan` 可为 auto、base、r1、r2。默认选择最近的双账单齐全月份，均未齐时取最后有记录的月份。手选无记录月份会返回空结果。有应报名单时核对整行缺失，未附名单时检查上月出现但当月缺失的项目。整月无记录或两月都漏掉的项目需独立名单。只有项目集合一致才比较汇总环比。

## 演示规则

| 规则 | 触发条件 | 参照 |
| --- | --- | --- |
| UNPLANNED | 明确零预算且已知支出为正，只提示已知金额 | 同月所选计划 |
| SPEND | 总成本高于计划至少 10% | 同月所选计划 |
| LABOR | 内部人力费用偏差绝对比例至少 15% | 同月所选计划的内部人力部分 |
| CPH | BPO CPH 变动绝对比例至少 12% | 上一自然月 |
| HC | 内部人数变化至少 3 人且绝对比例至少 15% | 上一自然月 |

共享资源仅参与 UNPLANNED。缺参照、参照为零或当前指标不完整时跳过相应比例判断。预算类信号分计划版本保存，环比类信号在同一快照内跨计划版本共用。同一项目命中多条规则时只按项目费用计算净偏差。多项人工影响额可能重叠，系统不直接相加。

## 复核演练

取 `view.alerts` 内实际返回的 `key`。首次 `rev` 为 0，后续使用最近一次保存返回的 `rev`。以下示例适用于刚创建的模拟工作区。

```json
{
  "epoch": 1, "key": "202610-P01:SPEND:r2", "rev": 0,
  "status": "confirmed", "tags": ["需求增量"],
  "note": "已核对新增场次，计价待查", "evidence": "模拟排班单 DEMO-18",
  "amount": null, "owner": "", "due": "", "action": "", "followup": ""
}
```

- `pending` 待核实、`excluded` 已排除、`data` 数据问题均需说明。所有状态都要求 `note`。可选 `amount` 为有符号整数美分。
- `confirmed` 已确认需要至少一个 `tags` 标签与 `evidence` 证据摘要。`active` 行动中另需 `owner`、`due`（YYYY-MM-DD）与 `action`。`closed` 已关闭还需 `followup`。按确认、行动、关闭依次推进，已关闭可重新转为待核实。
- `view.next` 列出每种状态可执行的转移，`view.tags` 给出可选标签。复核不改原始成本。历史回答保留生成时的结论，新问题会读取最新复核。
- 参数错误返回 400，来源不符返回 403，未找到返回 404，过时修订、切换账本或轮次冲突返回 409。发生冲突先重新加载并核对当前记录。`version` 是账本编号，`epoch` 表示本次启用期间，切回旧版也需要新 epoch。
