from typing import Any

from moneylanes.flows import parse_flows
from moneylanes.sim.engine import SimResult
from moneylanes.sim.model import Account


def _is_ru(locale: str) -> bool:
    return locale.lower().startswith("ru")


def _interest_label(currency: str, locale: str) -> str:
    return f"Проценты ({currency})" if _is_ru(locale) else f"Interest ({currency})"


def _interest_note(note: str, locale: str) -> str:
    prefix = "Monthly interest: "
    if _is_ru(locale) and note.startswith(prefix):
        return f"Ежемесячные проценты: {note.removeprefix(prefix)}"
    return note


def to_flows(
    results: list[SimResult] | tuple[SimResult, ...],
    title: str,
    groups: list[dict[str, str]],
    currencies: dict[str, dict[str, str]],
    sizing: dict[str, Any],
    kpis: list[dict[str, Any]] | None = None,
    subtitle: str = "",
    locale: str = "en",
    periods: str | list[dict[str, str]] = "monthly",
    max_columns: int = 7,
) -> dict[str, Any]:
    if not results:
        raise ValueError("to_flows requires at least one SimResult")
    start = results[0].scenario.start
    end = results[0].scenario.end
    opening = dict(results[0].scenario.opening)
    for res in results[1:]:
        if res.scenario.start != start or res.scenario.end != end:
            raise ValueError(
                "All scenarios exported together must share the same start and end dates"
            )
        if res.scenario.opening != opening:
            raise ValueError("All scenarios exported together must share the same opening balances")

    group_ids = {g["id"] for g in groups}
    merged_groups = list(groups)
    income_group_id = next((g["id"] for g in groups if g["id"] == "income"), None)

    accounts_map: dict[str, Account] = {}
    for res in results:
        for acc in res.scenario.accounts:
            accounts_map[acc.id] = acc
        for int_acc in res.interest_accounts:
            if int_acc.id in accounts_map:
                continue
            target_group = income_group_id
            if target_group is None:
                target_group = "interest"
                if target_group not in group_ids:
                    group_label = "Проценты" if _is_ru(locale) else "Interest"
                    merged_groups.insert(0, {"id": target_group, "label": group_label, "sub": ""})
                    group_ids.add(target_group)
            accounts_map[int_acc.id] = Account(
                id=int_acc.id,
                label=_interest_label(int_acc.currency, locale),
                group=target_group,
                currency=int_acc.currency,
                kind="income",
            )

    accounts_out = [
        {
            "id": acc.id,
            "label": acc.label,
            "group": acc.group,
            "currency": acc.currency,
            "kind": acc.kind,
            **({"color": acc.color} if acc.color else {}),
            **({"allow_negative": True} if acc.allow_negative else {}),
        }
        for acc in accounts_map.values()
    ]

    scenarios_out: list[dict[str, Any]] = []
    for res in results:
        transfers_out = []
        for tx in res.transfers:
            entry: dict[str, Any] = {
                "date": tx.date.isoformat(),
                "from": tx.from_,
                "to": tx.to,
                "amount": round(tx.amount, 2),
                "note": _interest_note(tx.note, locale),
            }
            if tx.to_amount is not None:
                entry["to_amount"] = round(tx.to_amount, 2)
            transfers_out.append(entry)

        annotations_out = [
            {"date": ann.date.isoformat(), "text": ann.text, "level": ann.level}
            for ann in res.scenario.annotations
        ]
        for v in res.violations:
            text = (
                f"{v.label}: ниже {v.min_value:g} {v.currency} (мин. {v.min_seen:g})"
                if _is_ru(locale)
                else f"{v.label} below {v.min_value:g} {v.currency} (min {v.min_seen:g})"
            )
            annotations_out.append(
                {
                    "date": v.first_date.isoformat(),
                    "text": text,
                    "level": "warn",
                }
            )
        scenarios_out.append(
            {
                "id": res.scenario.id,
                "label": res.scenario.label,
                "transfers": transfers_out,
                "annotations": annotations_out,
            }
        )

    doc: dict[str, Any] = {
        "title": title,
        "subtitle": subtitle,
        "locale": locale,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "currencies": currencies,
        "sizing": sizing,
        "groups": merged_groups,
        "accounts": accounts_out,
        "opening": {aid: round(val, 2) for aid, val in opening.items()},
        "periods": periods,
        "max_columns": max_columns,
        "kpis": list(kpis or ()),
        "scenarios": scenarios_out,
    }
    parse_flows(doc)
    return doc
