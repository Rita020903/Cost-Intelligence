# Cost Intelligence

**[Live demo](https://rita020903.github.io/Cost-Intelligence/?lang=en)** · [60-second tour](https://rita020903.github.io/Cost-Intelligence/?lang=en&tour=1) · [中文](README.zh-CN.md) · [Portfolio](https://rita020903.github.io/Rita020903/) · [Download source](https://github.com/Rita020903/Cost-Intelligence/archive/refs/heads/main.zip)

**One project ran $15,000 over forecast. Why was the whole month only $8,300 over?** Follow the October variance from the monthly total to individual ledger rows. The other projects together came in $6,700 below plan.

**Can one missing row turn an overrun into savings?** Expand **What if one row is missing?** to see why the app holds the result at 8 of 9 rows. The revised rules passed **16/16** targeted application checks, up from **7/16**, covering bilingual follow-ups, missing rows and zero budgets. [Inspect the before-and-after evidence](docs/product-evaluation.md) · [Run offline](evaluate_product.py)

**“And last month?”** In my local test, Qwen2.5-1.5B-Instruct got October’s $23,500 right, then answered UNKNOWN. Naming the project, month and expense in a fresh chat recovered $18,100. It passed **5 of 40** Chinese prompts on the synthetic ledger, including **2 of 12** follow-ups. The standalone versions scored **3 of 12**. The demo uses code to query the ledger and calculate costs.

[Replay the exchange](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#H16) · [Compare two baselines](https://rita020903.github.io/Cost-Intelligence/docs/study.html?lang=en#A09) · [Scoring and reproduction](docs/model-evaluation.md)

[![October variance breakdown showing a $15,000 overrun at Seabreeze Subtitles, a $6,700 offset and an $8,300 net variance.](docs/screenshots/demo-en.jpg)](https://rita020903.github.io/Cost-Intelligence/?lang=en)

Under **Investigate the gap**, choose **Which project is most over budget?** Then ask “Why?” in the same conversation and open **View source rows**. Change the forecast version to recalculate the bridge.

**Test the follow-up.** Ask “Which project is most over budget?” then “What’s its CPH?” Seabreeze costs $2,400 per FTE-month, compared with $1,996 across all projects. The earlier version returned the portfolio value unless the reader asked “Why?” first. The chat now displays its reference, asks for a project when the reference is ambiguous and lets you edit the scope. [Run the regression cases](tests/test_scope.py).

> The demo runs Python and SQLite in your browser using Pyodide. Reloading resets the sample workspace. Run locally to keep ledgers, investigation notes and conversations across sessions.

[CSV schema](docs/data.md) · [Conversation examples](docs/chat.md) · [Local API](docs/api.md)

## Internship work and reconciliation results

I independently developed v0 through v2 of a bilingual cost dashboard covering **20 projects**. A missing invoice could make a project appear to be under budget. I flagged forecast entries awaiting actuals so reviewers could check for a late bill before reporting savings. Follow-up questions kept the project and month in scope so a reviewer could trace a variance back to the underlying entries.

In a later reconciliation, I checked the breakdown against **35 independent control totals**. After splitting the entries, I verified that **costs and headcount matched the original totals in every month reviewed**. Reviewers could drill into the allocations knowing that the split preserved both monthly totals.

## How the dashboard evolved

I started with filters and breakdowns for labor and machine costs. Next I added investigation rules and made missing evidence visible. Later I separated staffing measures and comparison periods so reviewers could tell a forecast overrun from an increase since last month.

## Public demo with simulated data

I rebuilt those decisions here with a fictional ledger and a local question parser. The dashboard and follow-up answers use [the same calculations](cost/analytics.py).

| Question | What changed in the public version | How to check it |
| --- | --- | --- |
| Where is the overrun? | I added project-level comparisons alongside the total. Underspending elsewhere can hide a large overrun. | Open **Budget** in October. Positive variances total $18,500. Projects below forecast offset $10,200, bringing the net to $8,300. |
| What evidence would explain it? | I separated the arithmetic from the operational notes. A rush order gives a reviewer a lead. Confirming the cause requires evidence. | In **Investigations**, open Seabreeze Subtitles and check what is still unverified. |
| Which comparison are we making? | I separated actuals against forecast from changes since last month, and in-house headcount from outsourced full-time equivalents (FTE). | Follow the questions below. Switch to November to see how a missing bill affects totals. |

**I’d request the timesheet and rate card before attributing the overrun to rush work.** Seabreeze spent $6,000 more on outsourced labor than in September at the same 15 FTE. That explains a $400 increase per FTE-month. The forecast only breaks out in-house labor, so the ledger alone cannot tell us how much of the $15,000 forecast gap came from rush work.

English is the default. Switch with **EN / 中文**. The local parser accepts short questions in either language. The chat renders responses in the selected language. API responses and source exports retain their original values.

## Run locally

The local app uses a browser UI and a Python HTTP server. With Python 3.10+ and SQLite installed, run this command from the folder containing `run.py`.

```sh
python3 run.py
```

On Windows use `py -3 run.py`. Open [the local dashboard](http://127.0.0.1:8771/) and press Ctrl+C in the terminal to stop. No packages, model keys or accounts are required. Use `--port 8772` to change the port or `--data ./blank --empty` to start with a new empty workspace. Existing workspaces keep their state.

## Try the sample case

The October 2026 ledger has $308,900 in actual costs against a $300,600 rolling forecast. One project alone is $15,000 over plan. The other projects together offset $6,700. Go to **Ask about costs** and send these messages one at a time.

| Question | What to check |
| --- | --- |
| Which project is most over budget? | Find the largest overrun, Seabreeze Subtitles. |
| Why? | Compare the $65,000 actual with the $50,000 forecast. Check ledger rows `202610-P01` and `202609-P01`. |
| What about CPH? | $36,000 of outsourced labor divided by 15 FTE gives $2,400 per FTE-month. |
| Last month? | The same project in September cost $2,000 per FTE-month. |

**View source rows** opens cited rows. **View on dashboard** restores the answer scope. **Investigations** lets a reviewer confirm a cause, assign an action and close it with a follow-up. Evidence is required for confirmation. Flags alone do not establish causes. Try November for a missing machine bill, an outstanding supplier invoice and a partially missing forecast.

**Ledgers** offers a UTF-8 CSV template. Imports create complete snapshots and keep earlier reviews separate. The CSV uses dollars and the JSON API uses integer cents. Auto mode chooses one forecast vintage per month without mixing in older values to fill individual gaps. Actual cost combines outsourced labor, in-house labor, machine costs and crowd testing. Supplier invoices are reconciled separately. Crowd testing is included in the BPO ledger and excluded from BPO CPH.

## Limits and tests

Questions use a deterministic local parser with month and metric carry-over. The annual view lives in the budget tab. The default SQLite file at `.cost/cost.sqlite3` contains unencrypted local data and conversations. Only use authorized, de-identified records. Keep private exports and databases outside version control. This is a single-user loopback service without accounts or hosted integrations.

Run `python3 -m unittest discover -v` to test calculations, snapshots, conversation handling, reviews and HTTP behavior. The [conversation tests](tests/test_chat.py) verify that English and Chinese follow-ups use the same filters and cite the matching ledger rows. The HTTP tests use an ephemeral local port.

[MIT License](LICENSE)

[Build and deploy the browser demo](demo/README.md)
