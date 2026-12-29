# Cost Intelligence

**[Try the live demo](https://rita020903.github.io/Cost-Intelligence/)** · [中文](README.zh-CN.md) · [Download source](https://github.com/Rita020903/Cost-Intelligence/archive/refs/heads/main.zip)

One project overspent by $15,000. The entire month was only $8,300 over forecast. Ask **Which project is most over budget?** and follow up with **Why?** to see what offset the difference.

> The demo runs Python and SQLite in your browser using Pyodide. Reloading resets the sample workspace. Run locally to keep ledgers, investigation notes and conversations across sessions.

[CSV schema](docs/data.md) · [Conversation examples](docs/chat.md) · [Local API](docs/api.md)

The local app combines a browser UI with a Python HTTP server and SQLite. Start with a variance, inspect the ledger, compare staffing and unit costs, then record a decision with evidence. All sample data is fictional. English is the default. Switch with **EN / 中文**. The local parser accepts short questions in either language. The chat renders responses in the selected language. API responses and source exports retain their original values.

## Run locally

Use Python 3.10+ with SQLite. From the folder containing `run.py`, run the following command.

```sh
python3 run.py
```

On Windows use `py -3 run.py`. Open [the local dashboard](http://127.0.0.1:8771/) and press Ctrl+C in the terminal to stop. No packages, model keys or accounts are required. Use `--port 8772` to change the port or `--data ./blank --empty` to start with a new empty workspace. Existing workspaces keep their state.

## Try the sample case

The October 2026 ledger has $308,900 in actual costs against a $300,600 rolling forecast. One project alone is $15,000 over plan. The other projects together offset $6,700. Go to **Ask about costs** and send these messages one at a time.

| Question | What to check |
| --- | --- |
| Which project is most over budget? | Find the largest overrun, Seabreeze Subtitles. |
| Why? | Inspect plan variance, month-over-month movements and unverified observations separately. |
| What about CPH? | $36,000 of outsourced labor divided by 15 FTE gives $2,400 per FTE-month. |
| Last month? | The same project in September cost $2,000 per FTE-month. |

**View source rows** opens cited rows. **View on dashboard** restores the answer scope. **Investigations** lets a reviewer confirm a cause, assign an action and close it with a follow-up. Evidence is required for confirmation. Flags alone do not establish causes. Try November for a missing machine bill, an outstanding supplier invoice and a partially missing forecast.

**Ledgers** offers a UTF-8 CSV template. Imports create complete snapshots and keep earlier reviews separate. The CSV uses dollars and the JSON API uses integer cents. Auto mode chooses one forecast vintage per month without mixing in older values to fill individual gaps. Actual cost combines outsourced labor, in-house labor, machine costs and crowd testing. Supplier invoices are reconciled separately. Crowd testing is included in the BPO ledger and excluded from BPO CPH.

## Limits and tests

Questions use a deterministic local parser with month and metric carry-over. The annual view lives in the budget tab. The default SQLite file at `.cost/cost.sqlite3` contains unencrypted local data and conversations. Only use authorized, de-identified records. Keep private exports and databases outside version control. This is a single-user loopback service without accounts or hosted integrations.

Run `python3 -m unittest discover -v` to test calculations, snapshots, conversation handling, reviews and HTTP behavior. The HTTP tests use an ephemeral local port.

[MIT License](LICENSE)

[Build and deploy the browser demo](demo/README.md)
