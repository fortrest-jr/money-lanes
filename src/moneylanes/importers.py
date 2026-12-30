import csv
import io
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from moneylanes.flows import parse_flows

CURRENCY_SYMBOLS = {
    "EUR": ("€", "suffix"),
    "USD": ("$", "prefix"),
    "GBP": ("£", "prefix"),
    "JPY": ("¥", "prefix"),
    "CHF": ("CHF", "suffix"),
}


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip().lower()).strip("_")
    return cleaned or "item"


def _currency_spec(code: str) -> dict[str, str]:
    symbol, position = CURRENCY_SYMBOLS.get(code, (code, "suffix"))
    return {"symbol": symbol, "position": position}


def _infer_account_meta(raw_name: str, is_hledger: bool = False) -> tuple[str, str, str, str]:
    parts = [p.strip() for p in raw_name.split(":") if p.strip()]
    head = parts[0].lower() if parts else "accounts"
    if head in {"income", "revenues", "revenue"}:
        kind = "income"
        group_label = "Income"
        label = parts[-1] if len(parts) > 1 else raw_name
    elif head in {"expense", "expenses"}:
        kind = "expense"
        group_label = "Expenses"
        label = parts[-1] if len(parts) > 1 else raw_name
    else:
        kind = "asset"
        if is_hledger and head in {"assets", "asset", "liabilities", "liability", "equity"}:
            group_label = parts[1] if len(parts) > 1 else parts[0]
            label = " ".join(parts[2:]) if len(parts) > 2 else group_label
        elif len(parts) > 1:
            group_label = parts[0]
            label = " ".join(parts[1:])
        else:
            group_label = "Accounts"
            label = raw_name
    return _slug(raw_name), label, group_label, kind


def _build_flows_dict(
    transfers: list[dict[str, Any]],
    account_raw_names: dict[str, tuple[str, str, str, str]],
    account_currencies: dict[str, str],
    title: str,
    locale: str = "en",
    opening: dict[str, float] | None = None,
    base_currency: str | None = None,
    rates: dict[str, float] | None = None,
) -> dict[str, Any]:
    if not transfers:
        raise ValueError("No transfers found to import")
    dates = [date.fromisoformat(tx["date"]) for tx in transfers]
    currencies_used = sorted(set(account_currencies.values()))
    base = base_currency or currencies_used[0]
    currencies = {code: _currency_spec(code) for code in sorted(set(currencies_used) | {base})}
    sizing_rates = {
        code: float(rates[code]) if rates and code in rates else 1.0
        for code in currencies
        if code != base
    }

    group_order = {"income": 0, "asset": 1, "expense": 2}
    groups_map: dict[str, tuple[int, dict[str, str]]] = {}
    accounts: list[dict[str, Any]] = []
    for aid, (_orig, label, group_label, kind) in account_raw_names.items():
        gid = _slug(group_label)
        rank = group_order[kind]
        if gid not in groups_map or rank < groups_map[gid][0]:
            groups_map[gid] = (rank, {"id": gid, "label": group_label, "sub": ""})
        accounts.append(
            {
                "id": aid,
                "label": label,
                "group": gid,
                "currency": account_currencies[aid],
                "kind": kind,
            }
        )

    groups = [
        entry[1]
        for entry in sorted(groups_map.values(), key=lambda pair: (pair[0], pair[1]["label"]))
    ]
    doc = {
        "title": title,
        "subtitle": "",
        "locale": locale,
        "start": min(dates).isoformat(),
        "end": max(dates).isoformat(),
        "currencies": currencies,
        "sizing": {"base": base, "rates": sizing_rates},
        "groups": groups,
        "accounts": accounts,
        "opening": opening or {},
        "periods": "monthly",
        "max_columns": 7,
        "kpis": [],
        "scenarios": [
            {
                "id": "imported",
                "label": "Imported",
                "transfers": sorted(transfers, key=lambda tx: tx["date"]),
                "annotations": [],
            }
        ],
    }
    parse_flows(doc)
    return doc


def _register_account(
    raw_name: str,
    currency: str,
    is_hledger: bool,
    account_meta: dict[str, tuple[str, str, str, str]],
    account_currencies: dict[str, str],
) -> str:
    aid, label, group_label, kind = _infer_account_meta(raw_name, is_hledger=is_hledger)
    if aid not in account_meta:
        account_meta[aid] = (raw_name, label, group_label, kind)
        account_currencies[aid] = currency
    elif account_currencies[aid] != currency:
        aid = f"{aid}_{_slug(currency)}"
        if aid not in account_meta:
            account_meta[aid] = (raw_name, f"{label} ({currency})", group_label, kind)
            account_currencies[aid] = currency
    return aid


def _parse_amount(raw: str, row_desc: str) -> float:
    cleaned = raw.strip().replace(",", "").replace(" ", "")
    try:
        return float(cleaned)
    except ValueError as exc:
        raise ValueError(f"{row_desc}: invalid numeric amount '{raw}'") from exc


def import_csv_text(
    text: str,
    title: str = "Imported Cash Flow",
    locale: str = "en",
    opening: dict[str, float] | None = None,
    base_currency: str | None = None,
    rates: dict[str, float] | None = None,
) -> dict[str, Any]:
    reader = csv.DictReader(io.StringIO(text))
    required = {"date", "from", "to", "amount", "currency"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        missing = sorted(required - set(reader.fieldnames or ()))
        raise ValueError(f"CSV is missing required columns: {missing}")

    account_meta: dict[str, tuple[str, str, str, str]] = {}
    account_currencies: dict[str, str] = {}
    transfers: list[dict[str, Any]] = []

    for row_num, row in enumerate(reader, start=2):
        row_desc = f"CSV row {row_num}"
        tx_date = date.fromisoformat((row.get("date") or "").strip()).isoformat()
        src_name = (row.get("from") or "").strip()
        dst_name = (row.get("to") or "").strip()
        if not src_name or not dst_name:
            raise ValueError(f"{row_desc}: 'from' and 'to' must be non-empty")
        src_cur = (row.get("currency") or "").strip()
        if not src_cur:
            raise ValueError(f"{row_desc}: 'currency' must be non-empty")
        dst_cur = (row.get("to_currency") or "").strip() or src_cur
        amount = _parse_amount(row.get("amount") or "", row_desc)
        raw_to_amt = (row.get("to_amount") or "").strip()
        to_amount: float | None = _parse_amount(raw_to_amt, row_desc) if raw_to_amt else None
        src_id = _register_account(src_name, src_cur, False, account_meta, account_currencies)
        dst_id = _register_account(dst_name, dst_cur, False, account_meta, account_currencies)
        tx: dict[str, Any] = {
            "date": tx_date,
            "from": src_id,
            "to": dst_id,
            "amount": amount,
            "note": (row.get("note") or "").strip(),
        }
        if to_amount is not None:
            tx["to_amount"] = to_amount
        transfers.append(tx)

    return _build_flows_dict(
        transfers=transfers,
        account_raw_names=account_meta,
        account_currencies=account_currencies,
        title=title,
        locale=locale,
        opening=opening,
        base_currency=base_currency,
        rates=rates,
    )


def import_csv_file(path: Path, **kwargs: Any) -> dict[str, Any]:
    return import_csv_text(Path(path).read_text(encoding="utf-8"), **kwargs)


def _hledger_posting_amount(row: dict[str, str], txnidx: str) -> float:
    raw_amt = (row.get("amount") or "").strip()
    if raw_amt:
        return _parse_amount(raw_amt, f"hledger transaction #{txnidx}")
    debit = (row.get("debit") or "").strip()
    credit = (row.get("credit") or "").strip()
    if debit:
        return _parse_amount(debit, f"hledger transaction #{txnidx}")
    if credit:
        return -_parse_amount(credit, f"hledger transaction #{txnidx}")
    raise ValueError(f"hledger transaction #{txnidx}: posting is missing amount/debit/credit")


def import_hledger_csv_text(
    text: str,
    title: str = "Imported hledger Forecast",
    locale: str = "en",
    opening: dict[str, float] | None = None,
    base_currency: str | None = None,
    rates: dict[str, float] | None = None,
) -> dict[str, Any]:
    reader = csv.DictReader(io.StringIO(text))
    required = {"txnidx", "date", "account"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        missing = sorted(required - set(reader.fieldnames or ()))
        raise ValueError(f"hledger CSV is missing required columns: {missing}")

    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in reader:
        txnidx = (row.get("txnidx") or "").strip()
        if not txnidx:
            raise ValueError("hledger CSV contains a row without 'txnidx'")
        grouped[txnidx].append(row)

    account_meta: dict[str, tuple[str, str, str, str]] = {}
    account_currencies: dict[str, str] = {}
    transfers: list[dict[str, Any]] = []

    for txnidx, postings in grouped.items():
        if len(postings) != 2:
            raise ValueError(
                f"hledger transaction #{txnidx} has {len(postings)} postings; "
                "only 2-posting transactions are supported"
            )
        parsed = []
        for p in postings:
            amt = _hledger_posting_amount(p, txnidx)
            cur = (p.get("commodity") or "").strip()
            if not cur:
                raise ValueError(f"hledger transaction #{txnidx}: posting is missing commodity")
            acc = (p.get("account") or "").strip()
            if not acc:
                raise ValueError(f"hledger transaction #{txnidx}: posting is missing account")
            parsed.append((acc, cur, amt, p))
        neg = [entry for entry in parsed if entry[2] < 0]
        pos = [entry for entry in parsed if entry[2] > 0]
        if len(neg) != 1 or len(pos) != 1:
            raise ValueError(
                f"hledger transaction #{txnidx}: expected one negative and one positive posting"
            )
        src_acc, src_cur, src_amt, src_row = neg[0]
        dst_acc, dst_cur, dst_amt, _dst_row = pos[0]
        src_id = _register_account(src_acc, src_cur, True, account_meta, account_currencies)
        dst_id = _register_account(dst_acc, dst_cur, True, account_meta, account_currencies)
        tx_date = date.fromisoformat((src_row.get("date") or "").strip()).isoformat()
        note = (src_row.get("description") or "").strip()
        tx: dict[str, Any] = {
            "date": tx_date,
            "from": src_id,
            "to": dst_id,
            "amount": abs(src_amt),
            "note": note,
        }
        if src_cur != dst_cur:
            tx["to_amount"] = abs(dst_amt)
        transfers.append(tx)

    return _build_flows_dict(
        transfers=transfers,
        account_raw_names=account_meta,
        account_currencies=account_currencies,
        title=title,
        locale=locale,
        opening=opening,
        base_currency=base_currency,
        rates=rates,
    )


def import_hledger_csv_file(path: Path, **kwargs: Any) -> dict[str, Any]:
    return import_hledger_csv_text(Path(path).read_text(encoding="utf-8"), **kwargs)
