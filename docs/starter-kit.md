# Starter kit guide

This guide walks through creating your own private cash-flow plan without modifying the public library.

## 1. Set up a private folder

```bash
mkdir -p private
cp templates/context.md private/context.md
cp templates/decisions.md private/decisions.md
```

`private/` is listed in `.gitignore`, so your numbers stay local.

## 2. Choose your workflow

### Option A: Generic CSV

Prepare a CSV with headers `date,from,to,amount,currency,to_amount,to_currency,note`:

```bash
uv run moneylanes import-csv private/transfers.csv -o private/flows.json --base EUR --rate USD=0.92
uv run moneylanes build private/flows.json -o private/report.html
```

Account prefixes `Income:` and `Expense:`/`Expenses:` set the account kind automatically. `Group:Account` creates visual groups.

> **Opening balances:** `import-csv` emits `"opening": {}` because a transfer log has no initial snapshots. Fill in `opening` in the generated `flows.json` before building, or spending from pre-existing balances will trigger negative-balance warnings.

### Option B: `hledger` forecast (experimental)

Export forecasted 2-posting transactions from `hledger` and convert them:

```bash
hledger -f forecast.journal print --forecast -O csv > private/hledger.csv
uv run moneylanes import-hledger private/hledger.csv -o private/flows.json --base EUR --rate USD=0.92
uv run moneylanes build private/flows.json -o private/report.html
```

Split transactions with more than 2 postings are rejected with the offending `txnidx`.

> **Opening balances:** `import-hledger` also emits `"opening": {}`. Add starting balances for asset accounts in `flows.json` before running `moneylanes build`.

### Option C: Python simulation (`moneylanes.sim`)

Copy `examples/demo/build_demo.py` to `private/model.py` and customize:

- `GROUPS`, `CURRENCIES`, `SIZING`
- `ACCOUNTS` (rates, capitalization mode, kinds)
- `OPENING` balances
- `Scenario` objects with `Recurring` and one-off `Transfer` events plus `MinBalance` checks
- Export multiple scenarios with `to_flows(...)`, write `private/flows.json`, and run `moneylanes build`.

If you work with an AI coding agent, point it at `AGENTS.md` and `private/context.md`.

## 3. Verify before acting

- Check that each currency is balanced separately: `ending = opening + inflows - outflows + interest`.
- Confirm all `warn` annotations (minimum-balance violations and negative balances) are intentional.
- Record chosen actions and trade-offs in `private/decisions.md`.
