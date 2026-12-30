# `flows.json` format

`flows.json` is the input schema accepted by `moneylanes build`. All calculations run in Python; the HTML renderer receives a compiled view-model and performs no financial math.

## Top-level object

```json
{
  "title": "Sample Household Cash Flow",
  "subtitle": "Optional subtitle",
  "locale": "en",
  "start": "2030-01-01",
  "end": "2030-03-31",
  "currencies": {
    "EUR": { "symbol": "€", "position": "suffix" },
    "USD": { "symbol": "$", "position": "prefix" }
  },
  "sizing": { "base": "EUR", "rates": { "USD": 0.92 } },
  "groups": [
    { "id": "north", "label": "North Bank", "sub": "daily + savings" }
  ],
  "accounts": [
    {
      "id": "checking",
      "label": "Checking",
      "group": "north",
      "currency": "EUR",
      "kind": "asset",
      "color": null,
      "allow_negative": false
    }
  ],
  "opening": { "checking": 1250.0 },
  "periods": "monthly",
  "max_columns": 7,
  "kpis": [
    { "label": "Emergency reserve", "accounts": ["savings"], "groups": [], "currency": "EUR", "min": 3000 }
  ],
  "scenarios": [
    {
      "id": "base",
      "label": "Base",
      "transfers": [
        {
          "date": "2030-01-05",
          "from": "salary",
          "to": "checking",
          "amount": 2900,
          "to_amount": null,
          "note": "Monthly salary"
        }
      ],
      "annotations": [
        { "date": "2030-02-18", "text": "Planned purchase", "level": "info" }
      ]
    }
  ]
}
```

## Field rules

- `locale`: BCP-47 locale tag used for dates and numbers (`en` and `ru` have built-in UI labels; others fall back to English labels).
- `start`, `end`: inclusive ISO dates (`YYYY-MM-DD`), with `start <= end`.
- `currencies`: non-empty map from currency code to `{symbol, position}` (`prefix` or `suffix`).
- `sizing`: `base` currency plus positive `rates` for every other currency. **Rates only scale ribbon widths; totals and KPIs are always computed per currency separately.**
- `groups`: visual horizontal bands in default display order. Users can drag bands vertically in the HTML report.
- `accounts`:
  - `kind`: `asset`, `income`, or `expense`.
  - `group` and `currency` must exist in `groups` and `currencies`.
  - `color`: optional CSS color string; otherwise assigned from the built-in theme palette.
  - `allow_negative`: if `false`, going below zero generates an automatic `warn` annotation rather than failing.
- `opening`: initial balances at `start` for `asset` accounts only.
- `periods`: `"monthly"` or an explicit list of `{id, label, start, end}` objects within `[start, end]`.
- `max_columns`: maximum number of event date buckets per period (in addition to the opening column).
- `kpis`: optional balance checks shown beside per-currency totals. Each KPI sums unique matching `asset` accounts in `accounts` and `groups` restricted to `currency`.
- `scenarios`: one or more named timelines. If more than one scenario is provided, the UI renders a scenario switcher.
- `transfers`:
  - `date` must be within `[start, end]`.
  - `from` and `to` must reference distinct accounts.
  - `amount` must be strictly positive.
  - Cross-currency transfers require a positive `to_amount` in the target account's currency.
  - Same-currency transfers omit `to_amount` (or set it equal to `amount`).
- `annotations`: optional dated notes with `level` set to `"info"` or `"warn"`.
