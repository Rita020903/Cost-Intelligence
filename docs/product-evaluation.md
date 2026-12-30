# When one missing row changes the decision

[中文](#中文) · [Try the October ledger](https://rita020903.github.io/Cost-Intelligence/?lang=en) · [Recorded baseline](product-baseline.json) · [Runnable checks](../evaluate_product.py)

**Would you report savings?** In October the full ledger contains $308,900 of actuals against a $300,600 R2 plan. Omit Seabreeze Subtitles and the eight remaining rows show $243,900 against $250,600. Reporting the apparent $6,700 saving would reverse the actual $8,300 overrun. Open **What if one row is missing?** on the overview to inspect the withheld result and source row `202610-P01`. The example removes a row only in a copy.

## Before and after

I ran the same fixed cases on [the original application](https://github.com/Rita020903/Cost-Intelligence/tree/fadc7ef4e9046df3440d5284fef362f86d6dc521) and on the revised rules. The first run is stored with questions, observations and source IDs. The command below reads that capture and executes the current Python handlers against synthetic data.

| Cases | Recorded prior build | Revised build |
| --- | ---: | ---: |
| Five Chinese conversations | 1/5 | 5/5 |
| Five parallel English conversations | 2/5 | 5/5 |
| Six shared ledger scenarios | 4/6 | 6/6 |
| Total | **7/16** | **16/16** |

| ID | What had to work | Prior failures |
| --- | --- | --- |
| ZH1 / EN1 | List October overruns, ask “What's its CPH?”, then select Morningstar Dubbing. Require clarification before returning $1,909.09 per FTE-month and row 202610-P03. | Both reverted to the overrun ranking. |
| ZH2 / EN2 | Choose Seabreeze after clarification and move back to September under R2. Expect $2,000 per FTE-month. | Both lost the metric. |
| ZH3 / EN3 | A unique top overrun can be followed directly by CPH. Expect $2,400. | Neither |
| ZH4 / EN4 | Ask for Seabreeze machine cost in October, then for last month. Expect $2,100. | Chinese wording |
| ZH5 / EN5 | Continue the previous pattern with “Next month?” back to October. Expect $7,000. | Both |
| L1 / L2 | Reconcile the complete ledger, then withhold variance and the breakdown when a whole project is missing. | L2 reported apparent savings. |
| L3 / L4 | Explicit zero plan with $65,000 spent triggers an amount-only alert. Zero spend stays quiet. | L3 missed the alert. |
| L5 / L6 | Missing machine cost or missing R2 plan must block the variance. | Neither |

**Try the ambiguous conversation.** Ask “Which projects were over budget in October?” → “What's its CPH?” → “Morningstar Dubbing”. The calculation divides $21,000 of outsourced labor by 11 FTE. It excludes crowd testing. The answer should cite the project row. A project name alone resolves the missing subject while preserving the pending metric.

**Controls and limits.** A conversation counts once. Checks cover final project, month, metric, selected plan, amount text, leading source ID, project consistency of citations and whether a clarification without citations occurred. The ledger checks cover known amounts in cents, variance, alert presence, the missing project notice and availability of the variance breakdown. These targeted examples share data and wording. They measure regressions in the parser and arithmetic, with no browser, translation quality, user study, withheld set or production accuracy claim. The separate [local Qwen study](model-evaluation.md) scored 5/40 Chinese prompts under a different protocol. No model was rerun or improved here.

**Coverage policy.** In the import form attach an optional UTF-8 CSV headed `month,project` with one expected project per line, including shared rows. A listed month must include every received project. A complete roster can confirm that a project ended. Without a roster the app checks for names lost since the prior calendar month when the current month has records. A new project missing from both periods or a wholly absent month needs an independent roster. A never-seen name lacks filter dimensions and can only block the unfiltered rollup. Held months do not contribute to matched annual variance. Check the roster before reporting savings.

## Reproduce / 离线复跑

From the repository root with Python 3.12, standard library only. Run the last command with a new filename to save a full trace.

```sh
python3 -B evaluate_product.py
python3 -B -m unittest tests.test_product
python3 -B evaluate_product.py --save product-run.json
```

For an independent baseline replay, copy the current script into a separate local copy of commit `fadc7ef` and run it with `--save old-run.json`. The normal command needs no Git, downloads or model weights.

## 中文

**少一行，能把超支变成结余。** 10 月实际 308,900 美元，R2 计划 300,600 美元，超支 8,300 美元。删掉海风字幕后，只剩 8 行，实际小计 243,900 美元，对应计划 250,600 美元，表面上节余 6,700 美元。[打开总览](https://rita020903.github.io/Cost-Intelligence/?lang=zh)，展开「如果漏掉一行，偏差会怎样？」并核对 `202610-P01`。演练仅修改副本，原账本不变。

| 同一组应用回归用例 | 旧版实跑 | 新版实跑 |
| --- | ---: | ---: |
| 5 组中文对话 | 1/5 | 5/5 |
| 5 组英文平行对话 | 2/5 | 5/5 |
| 6 个共用账本场景 | 4/6 | 6/6 |
| 合计 | **7/16** | **16/16** |

- **先澄清，再继续。** 问「10月超支的项目有哪些？」→「它的 CPH 呢？」→「晨星配音」。旧版澄清后回到超支排名。新版保留待答的 CPH，用外包人力费 21,000 美元除以 11 FTE，得到每人月 1,909.09 美元，引用 `202610-P03`。另测了换项目后按 R2 追问上月、唯一榜首、机器费口语说法及上月再回下月。每段对话计一题，检查末轮项目、月份、指标、计划、金额文本、首条行号、引用项目是否一致，以及是否出现过无引用的澄清。
- **分开处理零值和缺失。** 共用场景覆盖齐账、缺整行、零计划有支出、零计划无支出、机器费缺失和 R2 缺失。核对已知小计、偏差、零预算信号、缺失项目提示和偏差拆解。计划明确为零，已知支出 65,000 美元时只提示金额，不计算百分比。缺少计划时保留空值。
- **如何确认项目已退出？** 导入时可附 UTF-8 名单，表头为 `month,project`，逐行列出该月全部应到项目和共享资源。名单必须覆盖当月已到记录。若确认项目退出，提供当月有效名单即可恢复汇总。未指定名单时，仅在当月有记录时检查上个自然月出现过、当月缺失的项目。连续两月都漏掉的新项目或整月无记录需要独立名单。历史中从未出现过的项目缺少维度，只能拦截未筛选汇总。未齐账月份不计入同口径年度偏差。
- **证据边界。** 上方命令读取[旧版实跑记录](product-baseline.json)，并在本机重跑新版算法。独立复核旧版时，把当前脚本复制到旧版 `fadc7ef` 的单独目录执行，使用 `--save old-run.json` 导出记录。样例共享模拟账本，围绕已知问题设计，未做盲测。结果仅验证规则和计算，不能推断线上准确率、界面翻译质量或实习收益。[原 Qwen 评测](model-evaluation.md#中文)仍为 5/40，任务和评分口径不同，本轮没有重新训练或评测模型。
