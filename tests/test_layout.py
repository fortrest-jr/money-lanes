from collections import defaultdict
from typing import Any

import pytest

from moneylanes.flows import parse_flows
from moneylanes.layout import build_view_model


def _make_doc(
    transfers: list[dict[str, Any]], max_columns: int = 7, kpis: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    return {
        "title": "Layout Test",
        "subtitle": "",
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
            {"id": "north", "label": "North Bank"},
            {"id": "river", "label": "River Bank"},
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
            {
                "id": "chk",
                "label": "Checking",
                "group": "north",
                "currency": "EUR",
                "kind": "asset",
            },
            {"id": "sav", "label": "Savings", "group": "north", "currency": "EUR", "kind": "asset"},
            {"id": "dep", "label": "Deposit", "group": "river", "currency": "EUR", "kind": "asset"},
            {
                "id": "usd",
                "label": "USD Wallet",
                "group": "river",
                "currency": "USD",
                "kind": "asset",
            },
            {"id": "rent", "label": "Rent", "group": "exp", "currency": "EUR", "kind": "expense"},
        ],
        "opening": {"chk": 1500, "sav": 3000, "dep": 4000, "usd": 200},
        "periods": "monthly",
        "max_columns": max_columns,
        "kpis": kpis or [],
        "scenarios": [
            {
                "id": "base",
                "label": "Base",
                "transfers": transfers,
                "annotations": [{"date": "2030-01-10", "text": "Rent due", "level": "info"}],
            }
        ],
    }


def test_intermediate_node_conservation_and_end_carry() -> None:
    doc = parse_flows(
        _make_doc(
            [
                {"date": "2030-01-05", "from": "salary", "to": "chk", "amount": 2900},
                {"date": "2030-01-10", "from": "chk", "to": "rent", "amount": 900},
                {"date": "2030-01-20", "from": "chk", "to": "sav", "amount": 600},
            ]
        )
    )
    vm = build_view_model(doc)
    jan = vm["scenarios"][0]["periods"][0]
    last_col = jan["columns"][-1]["index"]
    in_sum: dict[str, float] = defaultdict(float)
    out_sum: dict[str, float] = defaultdict(float)
    for link in jan["links"]:
        out_sum[link["s"]] += link["amount"]
        in_sum[link["t"]] += link["to_amount"]
    for node in jan["nodes"]:
        if node["kind"] == "asset" and 0 < node["col"] < last_col:
            assert in_sum[node["id"]] == pytest.approx(out_sum[node["id"]], abs=1e-6)
    chk_end = [n for n in jan["nodes"] if n["lane"] == "chk" and n["col"] == last_col]
    assert len(chk_end) == 1
    assert chk_end[0]["amount"] == pytest.approx(2900.0)


def test_off_chart_and_multicurrency_totals() -> None:
    doc = parse_flows(
        _make_doc(
            [
                {"date": "2030-01-10", "from": "chk", "to": "usd", "amount": 90, "to_amount": 100},
            ],
            kpis=[{"label": "North reserve", "groups": ["north"], "currency": "EUR", "min": 5000}],
        )
    )
    vm = build_view_model(doc)
    jan = vm["scenarios"][0]["periods"][0]
    off_ids = {item["id"] for item in jan["off_chart"]}
    assert off_ids == {"sav", "dep"}
    assert jan["totals_by_currency"]["EUR"] == pytest.approx(8410.0)
    assert jan["totals_by_currency"]["USD"] == pytest.approx(300.0)
    assert jan["kpis"][0]["value"] == pytest.approx(4410.0)
    assert jan["kpis"][0]["warn"] is True
    assert set(jan["group_shares_by_currency"].keys()) == {"EUR", "USD"}
    carry_links = [lk for lk in jan["links"] if lk["kind"] == "carry"]
    transfer_links = [lk for lk in jan["links"] if lk["kind"] == "transfer"]
    assert transfer_links[0]["currency"] == "EUR"
    assert transfer_links[0]["to_currency"] == "USD"
    assert transfer_links[0]["amount"] == pytest.approx(90.0)
    assert transfer_links[0]["to_amount"] == pytest.approx(100.0)
    assert len(carry_links) == 2


def test_column_bucketing_respects_max_columns() -> None:
    transfers = [
        {"date": f"2030-01-{day:02d}", "from": "salary", "to": "chk", "amount": 100}
        for day in range(1, 13)
    ]
    doc = parse_flows(_make_doc(transfers, max_columns=4))
    vm = build_view_model(doc)
    jan = vm["scenarios"][0]["periods"][0]
    assert len(jan["columns"]) == 5
    assert jan["columns"][1]["from"] == "2030-01-01"
    assert jan["columns"][1]["to"] == "2030-01-03"


def test_overdraft_emits_warn_annotation() -> None:
    doc = parse_flows(
        _make_doc(
            [
                {"date": "2030-01-05", "from": "chk", "to": "rent", "amount": 2200},
            ]
        )
    )
    vm = build_view_model(doc)
    jan = vm["scenarios"][0]["periods"][0]
    warns = [a for a in jan["annotations"] if a["level"] == "warn"]
    assert len(warns) == 1
    assert "Checking" in warns[0]["text"]
    assert warns[0]["date"] == "2030-01-05"


def test_same_column_passthrough_conserves_node_balance() -> None:
    raw = _make_doc(
        [
            {"date": "2030-01-05", "from": "salary", "to": "chk", "amount": 2900},
            {"date": "2030-01-05", "from": "chk", "to": "rent", "amount": 1200},
        ]
    )
    raw["opening"]["chk"] = 0
    doc = parse_flows(raw)
    vm = build_view_model(doc)
    jan = vm["scenarios"][0]["periods"][0]
    last_col = jan["columns"][-1]["index"]
    in_sum: dict[str, float] = defaultdict(float)
    out_sum: dict[str, float] = defaultdict(float)
    for link in jan["links"]:
        out_sum[link["s"]] += link["amount"]
        in_sum[link["t"]] += link["to_amount"]
    for node in jan["nodes"]:
        if node["kind"] == "asset" and 0 < node["col"] < last_col:
            assert in_sum[node["id"]] == pytest.approx(out_sum[node["id"]], abs=1e-6)
    assert jan["balances"]["chk"] == pytest.approx(1700.0)


def test_pre_period_overdraft_updates_opening_balance_without_error() -> None:
    raw = _make_doc(
        [
            {"date": "2030-01-05", "from": "chk", "to": "rent", "amount": 2200},
            {"date": "2030-02-05", "from": "salary", "to": "chk", "amount": 2900},
        ]
    )
    raw["periods"] = [{"id": "feb", "label": "Feb", "start": "2030-02-01", "end": "2030-02-28"}]
    doc = parse_flows(raw)
    vm = build_view_model(doc)
    feb = vm["scenarios"][0]["periods"][0]
    assert feb["balances"]["chk"] == pytest.approx(2200.0)
    assert feb["annotations"] == []


def test_russian_locale_localizes_auto_strings() -> None:
    raw = _make_doc(
        [
            {"date": "2030-01-05", "from": "chk", "to": "rent", "amount": 2200},
            {"date": "2030-01-05", "from": "salary", "to": "sav", "amount": 100},
            {"date": "2030-01-10", "from": "salary", "to": "chk", "amount": 2900},
        ]
    )
    raw["locale"] = "ru"
    doc = parse_flows(raw)
    vm = build_view_model(doc)
    jan = vm["scenarios"][0]["periods"][0]
    warns = [a["text"] for a in jan["annotations"] if a["level"] == "warn"]
    assert any("Отрицательный остаток на Checking" in w for w in warns)
    carry_notes = [lk["note"] for lk in jan["links"] if lk["kind"] == "carry"]
    assert any(n.startswith("Конечный остаток:") for n in carry_notes)
    assert any(n.startswith("Перенос остатка:") for n in carry_notes)
