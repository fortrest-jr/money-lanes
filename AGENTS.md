# Agent Instructions (`money-lanes`)

This repository is a generic cash-flow visualization and starter simulation toolkit.

## Working with a user's personal finance plan

1. **Keep all personal data in `private/`** (already gitignored). Never commit anything from `private/` and never place real balances, bank credentials, account numbers, names, or personal exports in tracked directories.
2. **Start from the templates:** copy `templates/context.md` to `private/context.md` and `templates/decisions.md` to `private/decisions.md`, then gather the user's currencies, accounts, bank rules, opening balances, horizon, goals, and liquidity constraints.
3. **Ask when bank rules are ambiguous:** interest accrual basis (365 vs 360 vs actual), payout/capitalization dates, early-withdrawal penalties, transfer fees, FX spreads, and balance thresholds must be confirmed with the user rather than guessed.
4. **Model scenarios in `private/model.py`** using `moneylanes.sim` (or custom Python extensions inside `private/`). Keep each scenario explicit and compare options via `to_flows(...)` rather than hardcoding UI sliders.
5. **Build the visual report:**
   ```bash
   uv run moneylanes build private/flows.json -o private/out.html
   ```
6. **Verify accounting invariants with pytest** before summarizing numbers:
   - Never silently convert or sum across currencies — check conservation per currency separately: `end = start + inflows - outflows + interest`.
   - Confirm no unintended overdrafts or `MinBalance` violations exist in recommended scenarios.
   - Check that sizing rates in `sizing.rates` are used solely for ribbon widths.

## Modifying the public toolkit

- Keep runtime code dependency-free (Python ≥ 3.12 standard library only).
- Do not add bank-specific, country-specific, currency-specific, or household-specific logic to `src/moneylanes/`.
- Run `uv run pytest -q`, `uvx ruff check .`, and `uvx ruff format --check .` before finishing.
