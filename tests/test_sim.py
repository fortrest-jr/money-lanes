from datetime import date

import pytest

from moneylanes.flows import parse_flows
from moneylanes.layout import build_view_model
from moneylanes.sim import Account, MinBalance, Recurring, Scenario, Transfer, run, to_flows


@pytest.fixture
def base_accounts() -> tuple[Account, ...]:
    return (
        Account(id="salary", label="Salary", group="income", currency="EUR", kind="income"),
        Account(id="checking", label="Checking", group="north", currency="EUR"),
        Account(id="savings", label="Savings", group="north", currency="EUR", annual_rate=0.0365),
        Account(id="usd_wallet", label="USD Wallet", group="cash", currency="USD"),
        Account(id="rent", label="Rent", group="spending", currency="EUR", kind="expense"),
    )


def test_recurring_clamps_month_end_days() -> None:
    rec = Recurring(
        day_of_month=31,
        from_="salary",
        to="checking",
        amount=100,
        start=date(2030, 1, 1),
        end=date(2030, 4, 30),
    )
    assert [tx.date for tx in rec.expand()] == [
        date(2030, 1, 31),
        date(2030, 2, 28),
        date(2030, 3, 31),
        date(2030, 4, 30),
    ]


def test_conservation_and_monthly_capitalization(base_accounts: tuple[Account, ...]) -> None:
    scenario = Scenario(
        id="base",
        label="Base",
        accounts=base_accounts,
        opening={"checking": 1400.0, "savings": 3650.0, "usd_wallet": 200.0},
        events=(
            Recurring(
                5, "salary", "checking", 2900.0, date(2030, 1, 1), date(2030, 2, 28), "Salary"
            ),
            Recurring(10, "checking", "rent", 900.0, date(2030, 1, 1), date(2030, 2, 28), "Rent"),
            Transfer(date(2030, 1, 15), "checking", "usd_wallet", 90.0, to_amount=100.0, note="FX"),
        ),
        start=date(2030, 1, 1),
        end=date(2030, 2, 28),
    )
    res = run(scenario)
    assert res.interest_earned["EUR"] == pytest.approx(11.32, abs=0.02)
    assert res.ending_balances["usd_wallet"] == pytest.approx(300.0)
    expected_eur = 1400.0 + 3650.0 + 2 * 2900.0 - 2 * 900.0 - 90.0 + res.interest_earned["EUR"]
    actual_eur = res.ending_balances["checking"] + res.ending_balances["savings"]
    assert actual_eur == pytest.approx(expected_eur, abs=0.05)
    assert res.uncapitalized_interest["savings"] == pytest.approx(10.25, abs=0.02)


def test_min_balance_violation_becomes_warn_annotation(base_accounts: tuple[Account, ...]) -> None:
    scenario = Scenario(
        id="low",
        label="Low Reserve",
        accounts=base_accounts,
        opening={"checking": 600.0, "savings": 1400.0, "usd_wallet": 0.0},
        events=(Transfer(date(2030, 1, 10), "checking", "rent", 400.0, note="Rent"),),
        start=date(2030, 1, 1),
        end=date(2030, 1, 31),
        checks=(MinBalance("Reserve", "EUR", 1800.0, accounts=("checking", "savings")),),
    )
    res = run(scenario)
    assert len(res.violations) == 1
    assert res.violations[0].first_date == date(2030, 1, 10)
    flows = to_flows(
        [res],
        title="Test",
        groups=[
            {"id": "income", "label": "Income"},
            {"id": "north", "label": "North"},
            {"id": "cash", "label": "Cash"},
            {"id": "spending", "label": "Spending"},
        ],
        currencies={
            "EUR": {"symbol": "€", "position": "suffix"},
            "USD": {"symbol": "$", "position": "prefix"},
        },
        sizing={"base": "EUR", "rates": {"USD": 0.9}},
    )
    warns = [a for a in flows["scenarios"][0]["annotations"] if a["level"] == "warn"]
    assert len(warns) == 1
    assert warns[0]["date"] == "2030-01-10"


def test_overdraft_emits_layout_warning(base_accounts: tuple[Account, ...]) -> None:
    scenario = Scenario(
        id="od",
        label="Overdraft",
        accounts=base_accounts,
        opening={"checking": 200.0},
        events=(Transfer(date(2030, 1, 10), "checking", "rent", 500.0, note="Big bill"),),
        start=date(2030, 1, 1),
        end=date(2030, 1, 31),
    )
    res = run(scenario)
    assert len(res.overdrafts) == 1
    assert res.overdrafts[0][1] == "checking"
    flows = to_flows(
        [res],
        title="OD",
        groups=[
            {"id": "income", "label": "Income"},
            {"id": "north", "label": "North"},
            {"id": "cash", "label": "Cash"},
            {"id": "spending", "label": "Spending"},
        ],
        currencies={
            "EUR": {"symbol": "€", "position": "suffix"},
            "USD": {"symbol": "$", "position": "prefix"},
        },
        sizing={"base": "EUR", "rates": {"USD": 0.9}},
    )
    vm = build_view_model(parse_flows(flows))
    warns = [a for a in vm["scenarios"][0]["periods"][0]["annotations"] if a["level"] == "warn"]
    assert len(warns) == 1
    assert "Checking" in warns[0]["text"]


def test_to_flows_localizes_russian_auto_strings(base_accounts: tuple[Account, ...]) -> None:
    scenario = Scenario(
        id="ru",
        label="RU",
        accounts=base_accounts,
        opening={"checking": 400.0, "savings": 3650.0, "usd_wallet": 0.0},
        events=(Transfer(date(2030, 1, 10), "checking", "rent", 200.0, note="Аренда"),),
        start=date(2030, 1, 1),
        end=date(2030, 2, 15),
        checks=(MinBalance("Резерв", "EUR", 5000.0, accounts=("checking", "savings")),),
    )
    res = run(scenario)
    flows = to_flows(
        [res],
        title="План",
        groups=[
            {"id": "income", "label": "Доход"},
            {"id": "north", "label": "Банк"},
            {"id": "cash", "label": "Наличные"},
            {"id": "spending", "label": "Расходы"},
        ],
        currencies={
            "EUR": {"symbol": "€", "position": "suffix"},
            "USD": {"symbol": "$", "position": "prefix"},
        },
        sizing={"base": "EUR", "rates": {"USD": 0.9}},
        locale="ru",
    )
    interest_acc = next(a for a in flows["accounts"] if a["id"] == "interest_eur")
    assert interest_acc["label"] == "Проценты (EUR)"
    interest_tx = next(
        tx for tx in flows["scenarios"][0]["transfers"] if tx["from"] == "interest_eur"
    )
    assert interest_tx["note"].startswith("Ежемесячные проценты:")
    warn = next(a for a in flows["scenarios"][0]["annotations"] if a["level"] == "warn")
    assert "ниже 5000 EUR (мин." in warn["text"]
