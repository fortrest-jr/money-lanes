# money-lanes

Timeline Sankey visualizer and starter cash-flow simulator for personal finance plans.

- Tracks **each currency separately** (sizing rates affect ribbon width only, never totals).
- Compiles a portable `flows.json` journal into a **single standalone HTML file** with zero external assets.
- Includes light and dark themes, scenario switching, period tabs, draggable group bands, lane highlighting, and tooltips.
- Ships with a **starter daily simulator** (`moneylanes.sim`), CSV and experimental `hledger` importers, and an **AI-agent starter kit** (`AGENTS.md` + `templates/`).
- Zero runtime dependencies (Python ≥ 3.12 stdlib only).

Russian documentation: [README.ru.md](README.ru.md).

## Quick start

```bash
uv run moneylanes demo -o out/demo.html
```

Open `out/demo.html` in any browser.

To regenerate the synthetic demo from Python:

```bash
uv run python examples/demo/build_demo.py
```

## CLI usage

```bash
# Render any flows.json to a standalone HTML report
uv run moneylanes build path/to/flows.json -o out/report.html

# Convert a generic transfers CSV into flows.json
uv run moneylanes import-csv examples/demo/transfers.csv -o out/csv_flows.json --base EUR --rate USD=0.92

# Convert `hledger print -O csv` (2-posting transactions only; experimental)
uv run moneylanes import-hledger forecast.csv -o out/hl_flows.json --base EUR --rate USD=0.92
```

## Documentation

- [`docs/format.md`](docs/format.md) — `flows.json` schema and invariants.
- [`docs/starter-kit.md`](docs/starter-kit.md) — step-by-step workflow for building your own plan (human or with an AI agent).
- [`AGENTS.md`](AGENTS.md) — instructions for AI coding agents working in a fork/clone.
- [`templates/`](templates/) — blank `context.md` and `decisions.md` scaffolds.

## Privacy

Put your personal files under `private/` (gitignored). Never commit real balances, account identifiers, or private exports.

## Development

```bash
uv run pytest -q
uvx ruff check .
uvx ruff format --check .
```

## Limitations

- `moneylanes.sim` is a simplified daily model (monthly 1st-of-month capitalization, no bank-specific fees, tax brackets, or tier rules). Extend it in `private/` for your own banks.
- The `hledger` importer supports 2-posting transactions only and has not been validated against every `hledger` CLI version.
- Scenarios replace interactive JS sliders: build multiple scenarios in `flows.json` to compare "what-if" options side by side.

## License

MIT — see [LICENSE](LICENSE).
