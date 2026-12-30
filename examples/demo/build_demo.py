import json
from datetime import date
from pathlib import Path

from moneylanes.bundle import build_html_file
from moneylanes.sim import Account, MinBalance, Recurring, Scenario, Transfer, run, to_flows

START = date(2030, 1, 1)
END = date(2030, 3, 31)

GROUPS = [
    {"id": "income", "label": "Income", "sub": "inflows"},
    {"id": "cash", "label": "Cash", "sub": "wallet"},
    {"id": "north", "label": "North Bank", "sub": "daily + savings"},
    {"id": "river", "label": "River Bank", "sub": "term deposit"},
    {"id": "spending", "label": "Spending", "sub": "expenses"},
]

CURRENCIES = {
    "EUR": {"symbol": "€", "position": "suffix"},
    "USD": {"symbol": "$", "position": "prefix"},
}

SIZING = {"base": "EUR", "rates": {"USD": 0.92}}

ACCOUNTS = (
    Account(id="salary", label="Salary", group="income", currency="EUR", kind="income"),
    Account(id="side_gig", label="Side gig", group="income", currency="USD", kind="income"),
    Account(id="checking", label="Checking", group="north", currency="EUR"),
    Account(id="savings", label="Savings 3%", group="north", currency="EUR", annual_rate=0.03),
    Account(id="deposit", label="Deposit 4%", group="river", currency="EUR", annual_rate=0.04),
    Account(id="usd_wallet", label="USD wallet", group="cash", currency="USD"),
    Account(id="rent", label="Rent", group="spending", currency="EUR", kind="expense"),
    Account(id="groceries", label="Groceries", group="spending", currency="EUR", kind="expense"),
    Account(id="laptop", label="Laptop", group="spending", currency="EUR", kind="expense"),
)

OPENING = {
    "checking": 1250.0,
    "savings": 3400.0,
    "deposit": 2700.0,
    "usd_wallet": 400.0,
}

BASE_EVENTS = (
    Recurring(5, "salary", "checking", 2900.0, START, END, "Monthly salary"),
    Recurring(12, "side_gig", "usd_wallet", 450.0, START, END, "Freelance payout"),
    Recurring(8, "checking", "rent", 1100.0, START, END, "Apartment rent"),
    Recurring(15, "checking", "groceries", 550.0, START, END, "Groceries and utilities"),
    Recurring(20, "checking", "savings", 600.0, START, END, "Monthly savings transfer"),
)

CHECKS = (MinBalance("Emergency reserve", "EUR", 3000.0, accounts=("savings",)),)

KPIS = [
    {"label": "Emergency reserve", "accounts": ["savings"], "currency": "EUR", "min": 3000},
]


def build_demo_flows_dict() -> dict:
    scenarios = (
        Scenario(
            id="base",
            label="Base",
            accounts=ACCOUNTS,
            opening=OPENING,
            events=BASE_EVENTS,
            start=START,
            end=END,
            checks=CHECKS,
        ),
        Scenario(
            id="laptop",
            label="Buy laptop in February",
            accounts=ACCOUNTS,
            opening=OPENING,
            events=BASE_EVENTS
            + (
                Transfer(
                    date(2030, 2, 17), "savings", "checking", 1250.0, note="Top up for laptop"
                ),
                Transfer(
                    date(2030, 2, 18), "checking", "laptop", 1250.0, note="Work laptop purchase"
                ),
            ),
            start=START,
            end=END,
            checks=CHECKS,
        ),
        Scenario(
            id="deposit",
            label="Move savings to deposit",
            accounts=ACCOUNTS,
            opening=OPENING,
            events=BASE_EVENTS
            + (
                Transfer(
                    date(2030, 1, 18), "savings", "deposit", 2250.0, note="Move to 4% deposit"
                ),
            ),
            start=START,
            end=END,
            checks=CHECKS,
        ),
    )
    results = [run(sc) for sc in scenarios]
    return to_flows(
        results=results,
        title="Sample Household Cash Flow (Q1 2030)",
        subtitle="Synthetic demo built with moneylanes.sim — EUR and USD tracked separately.",
        groups=GROUPS,
        currencies=CURRENCIES,
        sizing=SIZING,
        kpis=KPIS,
        locale="en",
    )


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    flows_path = Path(__file__).resolve().parent / "flows.json"
    html_path = repo_root / "out" / "demo.html"

    doc = build_demo_flows_dict()
    flows_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out = build_html_file(flows_path, html_path)
    print(f"Wrote {flows_path}")
    print(f"Built {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
