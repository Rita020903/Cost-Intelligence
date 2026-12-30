# Can Qwen reconcile a cost ledger?

[中文](#中文) · [Replay all 40 cases](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#H16) · [Raw responses](qwen-local.json) · [Cases](../study_cases.py) · [Scorer](../evaluate_model.py)

**I would keep the arithmetic in code and show the user which month and project each answer uses.** In one four-turn chat, Qwen correctly read October internal labor as $23,500. Asked “And last month?”, it returned `UNKNOWN`. Starting over with the same ledger and an explicit September question recovered $18,100. [Inspect the actual exchange](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#H16).

I tested Qwen2.5-1.5B-Instruct locally on the public demo’s fictional ledger. The model got the relevant rows, field definitions and formulas in Chinese. It had no calculator, database or application tools. The live demo uses Python and SQLite. Its [conversation regression tests](../tests/test_scope.py) and my internship reconciliation work have separate scopes.

| Primary tasks | Strict pass | Wrong answer in accepted format | Invalid format |
|---|---:|---:|---:|
| Cost analysis | 0/12 | 7 | 5 |
| Variance and evidence | 3/12 | 6 | 3 |
| Four chats of four turns | 2/16 | 12 | 2 |
| **Total** | **5/40** | **25** | **10** |

The 25 wrong answers split into **14 unwarranted UNKNOWN responses** and **11 incorrect numeric replies**. Those 11 include wrong field selections and an unsolicited number where a clarification was required. Only two of the 16 UNKNOWN responses were warranted. None of the four chats passed all turns.

### Where I would add checks

| Test | Observation | Product decision |
|---|---|---|
| [C01 · Invoice](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#C01) | Qwen returned $39,000, exactly the bill. The four booked components sum to $65,000. | Keep the invoice in reconciliation and show the components behind total spend. |
| [C06](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#C06) and [C07 · Missing costs](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#C07) | A recorded zero became UNKNOWN. With machine costs missing, it described the known $31,748 subtotal as complete. That response also failed the format check. | Distinguish zero, missing input and subtotal before generating prose. |
| [A09 · Prior month](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#A09) and [A10 · Forecast](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#A10) | With identical rows, the model gave $1,560 and $1,800. The correct increases were $48,600 − $43,200 = $5,400 and $48,600 − $45,100 = $3,500. Neither response identifies the cause of the error. | Name the baseline, then compute and display both operands. |
| [A05](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#A05) to [A07 · Evidence](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#A07) | Contract labor had the largest monthly increase. Qwen picked it and withheld unsupported amounts for the machine budget gap and rush work. | A cost movement is measurable. A causal claim still needs an approved rate and hours. |

### What survived a follow-up?

The four opening questions scored **0/4**. The remaining 12 turns scored **2/12**. Each also ran in a fresh chat with the same ledger and an explicit target, scoring **3/12**. Controls are additional calls, excluded from the 40. H14 retained two possible projects and required clarification. H15 already named the scope.

| Outcome | Pairs | Cases |
|---|---:|---|
| Both passed | 1 | H03 |
| Only the standalone question passed | 2 | [H12](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#H12), [H16](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#H16) |
| Only the follow-up passed | 1 | H15 |
| Both failed strict scoring | 8 | H02, H04, H06, H07, H08, H10, H11, H14 |

H12 returned October’s $36,000 for September’s $30,000. The model had already picked the wrong project in H09. H13 listed only one of two projects, complicating H14. H16 is clearer because the immediately preceding answer was right. The controls change both wording and history, so the comparison alone cannot isolate memory loss. In H06–H08 both variants repeatedly returned UNKNOWN even when supplied with a precise budget version.

### Protocol and scoring

- One fixed run, 52 generations. Every primary task outside the chats starts fresh. In a chat, previous questions and **unaltered model outputs** stay in order. Each standalone comparison starts with an empty history. The model receives no case IDs, translations, scoring rules with answers or corrections. English text is a reading aid.
- [Ledger generator](../cost/data.py) stores integer cents. These prompts use whole USD. CPH here means contract labor divided by total full-time equivalents for the month. A variance is actual minus the selected forecast. The reference uses the intended scope even after earlier mistakes.
- One number, code, project list, UNKNOWN or CLARIFY. Exact decimal equality after normalizing common currency notation, grouping and signs. Case and project order are ignored. Explanations, partial calculations and extra words fail the format check. The 40-token limit can truncate long replies.
- Of 10 invalid primary and 3 invalid control responses, **A12** in the main run and **H02/H10** in the controls had a readable correct answer with extra text. Counting those in a separate manual reading gives 6/40 and 5/12 respectively. The published strict scores are unchanged. Follow-ups still score 2/12.
- This is a small, purpose-built diagnostic on one quantized checkpoint and prompt. It cannot estimate production accuracy, English performance or the effect of connecting a calculator.

## 中文

[逐题回放](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#H16) · [答案错误](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh&result=wrong) · [格式不合规](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh&result=invalid)

**成本金额交给程序计算，每次追问都显示项目、月份和预算版本。** 我用公开版的模拟账本，在本机给 Qwen2.5-1.5B-Instruct 出了 40 道中文题。模型看得到相关行和公式，不能调用计算器、数据库或应用工具。在线版仍用 Python 和 SQLite 查账。这次评测与实习对账、应用回归测试分开记录。

| 主测 | 严格通过 | 格式合规但答错 | 格式不合规 |
|---|---:|---:|---:|
| 成本分析 | 0/12 | 7 | 5 |
| 异常归因与证据 | 3/12 | 6 | 3 |
| 4 段对话，每段 4 轮 | 2/16 | 12 | 2 |
| **合计** | **5/40** | **25** | **10** |

模型答了 16 次 UNKNOWN，仅 2 次符合预期。25 条格式合规的错误中，**14 条有答案却说不知道，11 条给错数字**。后者包含错选字段和该澄清却给数字的情况。4 段对话都没有全程答对。

### 哪些数字值得复核

- [C01 总额](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#C01) 里，模型答了 39,000 美元，恰好是结算单金额。外包、内部、机器、众测合计 65,000 美元。产品里应把对账单与已登记成本分开。
- [C06 零值](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#C06) 明确记了 0，模型却答 UNKNOWN。[C07 缺机器费](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#C07) 时，模型又把已知小计 31,748 说成完整总额，这条同时不符合格式。生成说明前应先校验数据完整性。
- 同一张账表，[A09 环比](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#A09) 应算 48,600 − 43,200 = 5,400，[A10 与当月 R2 比](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#A10) 应算 48,600 − 45,100 = 3,500。模型分别答 1,560 和 1,800。两题都错，无法由此认定模型交换了基准。看板应列出比较对象、两个原数和差额。
- [A05 至 A07](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#A05) 是归因组答对的 3 题。模型找到了环比增幅金额最大的外包人力，也在缺机器预算及加急工时、单价证据时拒绝报金额。确认业务原因仍要核对凭证。

### 哪些追问可能丢了条件

首问 **0/4**，后续追问 **2/12**。同一账本、开新会话写全条件后 **3/12**，单独计分。两种问法都过的只有 H03，只有追问通过的是 H15，只有独立重问通过的是 H12 和 H16。其余 8 对严格计分均未通过。

- [H16](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#H16) 上一轮答对晨星配音 10 月内部人力费 23,500，追问「上月呢？」却答 UNKNOWN。独立问 9 月同项目同费用，答对 18,100。
- [H12](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#H12) 应沿用 9 月的 30,000，模型给出 10 月的 36,000。此前 H09 已选错项目，可能存在错误传递。H13 只列出两个超支项目中的一个，H14 的指代也因此受影响。对照保留这两个候选，要求澄清。H15 本身已明确条件。
- [H06 至 H08](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=zh#H06) 切换预算和项目，两种问法都一直答 UNKNOWN。独立重问同时改变了措辞和历史，仅凭这些样例无法确定错误原因。

### 如何计分

52 次生成，每题只跑一次。对话逐轮保留模型原话，独立题和对照均清空历史。仅发送中文指令、账本和相应对话，不发送译文、答案或纠正。账本由美分换成整美元，CPH 为当月外包人力费用合计除以 FTE 合计。偏差为实际减所选预算。上轮答错时仍按原问题要求验算。

只收单个数字、项目编号或列表、类别代号、UNKNOWN 或 CLARIFY。统一常用金额符号、千分位、正负号和大小写，数字精确相等，项目列表忽略顺序。含解释、残缺算式等回复单列格式不合规。40 token 上限可能截断长回复。人工查看主测 10 条和对照 3 条格式问题，主测 A12、对照 H02 和 H10 可读出正确答案。如果额外接受这三条，主测为 6/40，对照为 5/12，追问仍为 2/12。正式结果保留原评分规则。这是单一量化模型、小样本和固定提示词的诊断，不能推算线上或英文表现。

## Reproduce locally · 本机复核

From the repository root with Python 3.12, recompute the grades, transcripts and totals from saved outputs. No model download is needed. 在仓库根目录运行以下命令，按原输出重建对话并复算分数，不需要模型。

```sh
python3 -B evaluate_model.py --check
python3 -B -m unittest tests.test_local_model
```

For a new run on Apple silicon, put the complete [pinned 4-bit MLX checkpoint](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit/tree/8b403126fc14f14cfc99bb4cfa72ecbc129ea677) in a local folder. The runner checks the weight digest, uses the tokenizer chat template, greedy decoding and a new output file. Runtime differences may affect outputs. 如需重新推理，请在 Apple 芯片电脑上准备完整的指定权重与分词器，替换模型目录。脚本校验权重后离线贪心解码，禁止覆盖既有结果。

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install mlx==0.33.0 mlx-lm==0.32.2 transformers==5.27.1
python3 -B evaluate_model.py --model-dir /path/to/local/model --out new-run.json
python3 -B evaluate_model.py --check new-run.json
```
