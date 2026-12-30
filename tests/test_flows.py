from datetime import date
from typing import Any

import pytest

from moneylanes.flows import parse_flows, resolve_periods


def _base_doc() -> dict[str, Any]:
    return {
        "title": "Sample Plan",
        "subtitle": "Test",
        "locale": "en",
        "start": "2030-01-01",
        "end": "2030-02-28",
        "currencies": {
            "EUR": {"symbol": "€", "position": "suffix"},
            "USD": {"symbol": "$", "position": "prefix"},
        },
        "sizing": {"base": "EUR", "rates": {"USD": 0.9}},
        "groups": [
            {"id": "inc", "label": "Income"},
            {"id": "bank", "label": "North Bank"},
            {"id": "exp", "label": "Spending"},
        ],
        "accounts": [
            {
                "id": "salary",
                "label": "Salary",
                "group": "inc",
                "currency": "EUR",
                "kind": "income",
            },
            {"id": "chk", "label": "Checking", "group": "bank", "currency": "EUR", "kind": "asset"},
            {"id": "usd", "label": "USD Cash", "group": "bank", "currency": "USD", "kind": "asset"},
            {"id": "rent", "label": "Rent", "group": "exp", "currency": "EUR", "kind": "expense"},
        ],
        "opening": {"chk": 500},
        "periods": "monthly",
        "max_columns": 5,
        "kpis": [{"label": "Checking", "accounts": ["chk"], "currency": "EUR", "min": 400}],
        "scenarios": [
            {
                "id": "base",
                "label": "Base",
                "transfers": [
                    {
                        "date": "2030-01-05",
                        "from": "salary",
                        "to": "chk",
                        "amount": 2000,
                        "note": "pay",
                    }
                ],
                "annotations": [{"date": "2030-01-05", "text": "Payday", "level": "info"}],
            }
        ],
    }


def test_parse_valid_doc_and_monthly_periods() -> None:
    doc = parse_flows(_base_doc())
    periods = resolve_periods(doc)
    assert len(periods) == 2
    assert periods[0].start == date(2030, 1, 1)
    assert periods[0].end == date(2030, 1, 31)
    assert periods[1].start == date(2030, 2, 1)
    assert periods[1].end == date(2030, 2, 28)


@pytest.mark.parametrize(
    ("mutator", "expected_msg"),
    [
        (
            lambda d: d["scenarios"][0]["transfers"].append(
                {"date": "2030-01-06", "from": "missing", "to": "chk", "amount": 10}
            ),
            "unknown source account",
        ),
        (
            lambda d: d["scenarios"][0]["transfers"].append(
                {"date": "2030-01-06", "from": "chk", "to": "usd", "amount": 100}
            ),
            "requires 'to_amount'",
        ),
        (
            lambda d: d["scenarios"][0]["transfers"].append(
                {
                    "date": "2030-01-06",
                    "from": "salary",
                    "to": "chk",
                    "amount": 100,
                    "to_amount": 90,
                }
            ),
            "mismatched to_amount",
        ),
        (
            lambda d: d["scenarios"][0]["transfers"].append(
                {"date": "2030-01-06", "from": "chk", "to": "rent", "amount": -10}
            ),
            "amount must be positive",
        ),
        (
            lambda d: d["scenarios"][0]["transfers"].append(
                {"date": "2030-03-01", "from": "chk", "to": "rent", "amount": 10}
            ),
            "outside document range",
        ),
        (lambda d: d["opening"].update({"salary": 100}), "only allowed for asset"),
        (
            lambda d: d["accounts"].append(
                {"id": "bad", "label": "Bad", "group": "bank", "currency": "GBP", "kind": "asset"}
            ),
            "unknown currency",
        ),
        (lambda d: d["sizing"]["rates"].pop("USD"), "missing a conversion rate"),
    ],
)
def test_validation_errors(mutator: Any, expected_msg: str) -> None:
    doc = _base_doc()
    mutator(doc)
    with pytest.raises(ValueError, match=expected_msg):
        parse_flows(doc)


def test_cross_currency_transfer_accepted() -> None:
    doc = _base_doc()
    doc["scenarios"][0]["transfers"].append(
        {"date": "2030-01-10", "from": "chk", "to": "usd", "amount": 100, "to_amount": 110}
    )
    parsed = parse_flows(doc)
    assert parsed.scenarios[0].transfers[1].to_amount == 110.0
