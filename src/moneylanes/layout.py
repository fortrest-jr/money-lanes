from collections import defaultdict
from datetime import date
from typing import Any

from moneylanes.flows import (
    AccountSpec,
    AnnotationSpec,
    FlowsDocument,
    GroupSpec,
    PeriodSpec,
    ScenarioSpec,
    TransferSpec,
    resolve_periods,
)

EPS = 1e-9
GROUP_PALETTE = (
    "var(--chart-1)",
    "var(--chart-2)",
    "var(--chart-3)",
    "var(--chart-4)",
    "var(--chart-5)",
    "var(--chart-6)",
)


def _account_color(
    account: AccountSpec,
    group_index: dict[str, int],
) -> str:
    if account.color:
        return account.color
    if account.kind == "income":
        return "var(--success)"
    if account.kind == "expense":
        return "var(--error)"
    idx = group_index.get(account.group, 0) % len(GROUP_PALETTE)
    return GROUP_PALETTE[idx]


def _group_color(group: GroupSpec, index: int) -> str:
    return GROUP_PALETTE[index % len(GROUP_PALETTE)]


def _bucket_dates(unique_dates: list[date], max_columns: int) -> list[list[date]]:
    if not unique_dates:
        return []
    count = min(len(unique_dates), max_columns)
    base_size, remainder = divmod(len(unique_dates), count)
    buckets: list[list[date]] = []
    offset = 0
    for i in range(count):
        size = base_size + (1 if i < remainder else 0)
        buckets.append(unique_dates[offset : offset + size])
        offset += size
    return buckets


def _is_ru(locale: str) -> bool:
    return locale.lower().startswith("ru")


def _apply_transfer_to_balances(
    tx: TransferSpec,
    accounts_by_id: dict[str, AccountSpec],
    balances: dict[str, float],
    overdrafts: list[AnnotationSpec] | None = None,
    locale: str = "en",
) -> None:
    src = accounts_by_id[tx.from_id]
    dst = accounts_by_id[tx.to_id]
    if src.kind == "asset":
        balances[src.id] -= tx.amount
        if overdrafts is not None and balances[src.id] < -EPS and not src.allow_negative:
            text = (
                f"Отрицательный остаток на {src.label}: {balances[src.id]:.2f} {src.currency}"
                if _is_ru(locale)
                else f"Negative balance on {src.label}: {balances[src.id]:.2f} {src.currency}"
            )
            overdrafts.append(
                AnnotationSpec(
                    date=tx.date,
                    text=text,
                    level="warn",
                )
            )
    if dst.kind == "asset":
        incoming = tx.to_amount if tx.to_amount is not None else tx.amount
        balances[dst.id] += incoming


def _build_period_view(
    doc: FlowsDocument,
    scenario: ScenarioSpec,
    period: PeriodSpec,
    opening_balances: dict[str, float],
    period_transfers: list[TransferSpec],
    accounts_by_id: dict[str, AccountSpec],
    group_index: dict[str, int],
    groups_by_id: dict[str, GroupSpec],
) -> tuple[dict[str, Any], dict[str, float]]:
    balances = dict(opening_balances)
    period_auto: list[AnnotationSpec] = []
    active_asset_ids: set[str] = set()
    for tx in period_transfers:
        if accounts_by_id[tx.from_id].kind == "asset":
            active_asset_ids.add(tx.from_id)
        if accounts_by_id[tx.to_id].kind == "asset":
            active_asset_ids.add(tx.to_id)

    unique_dates = sorted({tx.date for tx in period_transfers})
    buckets = _bucket_dates(unique_dates, doc.max_columns)
    tx_by_date: dict[date, list[TransferSpec]] = defaultdict(list)
    for tx in period_transfers:
        tx_by_date[tx.date].append(tx)

    columns: list[dict[str, Any]] = [
        {
            "index": 0,
            "from": period.start.isoformat(),
            "to": period.start.isoformat(),
            "kind": "start",
        }
    ]
    nodes: dict[str, dict[str, Any]] = {}
    links: list[dict[str, Any]] = []
    last_col: dict[str, int | None] = {}
    node_in_native: dict[str, float] = defaultdict(float)
    node_out_native: dict[str, float] = defaultdict(float)

    def ensure_node(account: AccountSpec, col: int, role: str | None = None) -> str:
        node_id = f"{account.id}@{col}"
        if node_id not in nodes:
            nodes[node_id] = {
                "id": node_id,
                "col": col,
                "lane": account.id,
                "group": account.group,
                "label": account.label,
                "currency": account.currency,
                "kind": account.kind,
                "color": _account_color(account, group_index),
                "amount": 0.0,
                **({"role": role} if role else {}),
            }
        return node_id

    for acc in doc.accounts:
        if acc.kind != "asset":
            continue
        if acc.id in active_asset_ids and balances[acc.id] > EPS:
            nid = ensure_node(acc, 0, role="start")
            nodes[nid]["amount"] = round(balances[acc.id], 2)
            node_in_native[nid] = balances[acc.id]
            last_col[acc.id] = 0
        else:
            last_col[acc.id] = None

    def add_link(
        src_id: str,
        dst_id: str,
        amount: float,
        currency: str,
        to_amount: float,
        to_currency: str,
        date_str: str,
        note: str,
        kind: str,
    ) -> None:
        if amount <= EPS:
            return
        width = amount * doc.sizing.rate_for(currency)
        links.append(
            {
                "s": src_id,
                "t": dst_id,
                "v": round(width, 4),
                "amount": round(amount, 2),
                "currency": currency,
                "to_amount": round(to_amount, 2),
                "to_currency": to_currency,
                "date": date_str,
                "note": note,
                "kind": kind,
            }
        )
        node_out_native[src_id] += amount
        node_in_native[dst_id] += to_amount

    for bucket_idx, bucket in enumerate(buckets, start=1):
        b_start = bucket[0]
        b_end = bucket[-1]
        columns.append(
            {
                "index": bucket_idx,
                "from": b_start.isoformat(),
                "to": b_end.isoformat(),
                "kind": "events",
            }
        )
        bucket_txs = [tx for d in bucket for tx in tx_by_date[d]]
        out_totals: dict[str, float] = defaultdict(float)
        in_totals: dict[str, float] = defaultdict(float)
        touched_assets: set[str] = set()
        for tx in bucket_txs:
            src = accounts_by_id[tx.from_id]
            dst = accounts_by_id[tx.to_id]
            if src.kind == "asset":
                out_totals[src.id] += tx.amount
                touched_assets.add(src.id)
            if dst.kind == "asset":
                in_totals[dst.id] += tx.to_amount if tx.to_amount is not None else tx.amount
                touched_assets.add(dst.id)

        pass_through_assets: set[str] = set()
        for aid in sorted(touched_assets):
            before = balances[aid]
            prev = last_col[aid]
            is_pass_through = (prev is None) or (before < out_totals[aid] - EPS)
            if is_pass_through and out_totals[aid] > EPS:
                pass_through_assets.add(aid)

        carried_from_prev: dict[str, bool] = {}
        for aid in sorted(touched_assets):
            acc = accounts_by_id[aid]
            before = balances[aid]
            prev = last_col[aid]
            dst_nid = ensure_node(acc, bucket_idx)
            if prev is not None and before > EPS:
                carry = before if aid in pass_through_assets else max(0.0, before - out_totals[aid])
                if carry > EPS:
                    src_nid = ensure_node(acc, prev)
                    date_lbl = (
                        f"{columns[prev]['to']}..{b_end.isoformat()}"
                        if columns[prev]["to"] != b_end.isoformat()
                        else b_end.isoformat()
                    )
                    carry_note = (
                        f"Перенос остатка: {acc.label}"
                        if _is_ru(doc.locale)
                        else f"Balance carried forward: {acc.label}"
                    )
                    add_link(
                        src_id=src_nid,
                        dst_id=dst_nid,
                        amount=carry,
                        currency=acc.currency,
                        to_amount=carry,
                        to_currency=acc.currency,
                        date_str=date_lbl,
                        note=carry_note,
                        kind="carry",
                    )
                    carried_from_prev[aid] = True

        for tx in bucket_txs:
            src = accounts_by_id[tx.from_id]
            dst = accounts_by_id[tx.to_id]
            to_amt = tx.to_amount if tx.to_amount is not None else tx.amount
            if src.kind == "income":
                src_nid = ensure_node(src, bucket_idx - 1)
            elif src.kind == "expense":
                src_nid = ensure_node(src, bucket_idx - 1)
            else:
                if src.id in pass_through_assets or last_col[src.id] is None:
                    src_nid = ensure_node(src, bucket_idx)
                else:
                    src_nid = ensure_node(src, last_col[src.id])

            dst_nid = ensure_node(dst, bucket_idx)
            add_link(
                src_id=src_nid,
                dst_id=dst_nid,
                amount=tx.amount,
                currency=src.currency,
                to_amount=to_amt,
                to_currency=dst.currency,
                date_str=tx.date.isoformat(),
                note=tx.note or f"{src.label} → {dst.label}",
                kind="transfer",
            )
            _apply_transfer_to_balances(
                tx, accounts_by_id, balances, period_auto, locale=doc.locale
            )

        for aid in touched_assets:
            if aid in carried_from_prev or in_totals[aid] > EPS or balances[aid] > EPS:
                last_col[aid] = bucket_idx

    last_col_idx = len(columns) - 1
    if last_col_idx == 0 and any(balances[aid] > EPS for aid in active_asset_ids):
        columns.append(
            {
                "index": 1,
                "from": period.end.isoformat(),
                "to": period.end.isoformat(),
                "kind": "end",
            }
        )
        last_col_idx = 1

    for acc in doc.accounts:
        if acc.kind != "asset" or acc.id not in active_asset_ids:
            continue
        prev = last_col.get(acc.id)
        if prev is not None and prev < last_col_idx and balances[acc.id] > EPS:
            src_nid = ensure_node(acc, prev)
            dst_nid = ensure_node(acc, last_col_idx, role="end")
            end_note = (
                f"Конечный остаток: {acc.label}"
                if _is_ru(doc.locale)
                else f"Ending balance: {acc.label}"
            )
            add_link(
                src_id=src_nid,
                dst_id=dst_nid,
                amount=balances[acc.id],
                currency=acc.currency,
                to_amount=balances[acc.id],
                to_currency=acc.currency,
                date_str=period.end.isoformat(),
                note=end_note,
                kind="carry",
            )
            last_col[acc.id] = last_col_idx

    for nid, node in nodes.items():
        if node["kind"] == "income":
            node["amount"] = round(node_out_native[nid], 2)
        elif node["kind"] == "expense":
            node["amount"] = round(node_in_native[nid], 2)
        else:
            node["amount"] = round(max(node_in_native[nid], node_out_native[nid]), 2)

    off_chart = [
        {
            "id": acc.id,
            "label": acc.label,
            "group": acc.group,
            "group_label": groups_by_id[acc.group].label,
            "currency": acc.currency,
            "amount": round(balances[acc.id], 2),
        }
        for acc in doc.accounts
        if acc.kind == "asset" and acc.id not in active_asset_ids and balances[acc.id] > EPS
    ]

    totals_by_currency: dict[str, float] = defaultdict(float)
    group_totals_by_currency: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for acc in doc.accounts:
        if acc.kind != "asset":
            continue
        bal = balances[acc.id]
        totals_by_currency[acc.currency] += bal
        if bal > EPS:
            group_totals_by_currency[acc.currency][acc.group] += bal

    totals_clean = {
        code: round(totals_by_currency[code], 2)
        for code in doc.currencies
        if code in totals_by_currency
    }

    shares_by_currency: dict[str, list[dict[str, Any]]] = {}
    for code, gmap in group_totals_by_currency.items():
        total = sum(gmap.values())
        if total <= EPS:
            continue
        shares_by_currency[code] = [
            {
                "group": g.id,
                "label": g.label,
                "color": _group_color(g, group_index[g.id]),
                "amount": round(gmap[g.id], 2),
                "pct": round((gmap[g.id] / total) * 100.0, 2),
            }
            for g in doc.groups
            if g.id in gmap and gmap[g.id] > EPS
        ]

    kpis_out: list[dict[str, Any]] = []
    for kpi in doc.kpis:
        matched_ids = set(kpi.accounts)
        for acc in doc.accounts:
            if acc.kind == "asset" and acc.group in kpi.groups:
                matched_ids.add(acc.id)
        value = sum(
            balances[aid]
            for aid in matched_ids
            if accounts_by_id[aid].kind == "asset" and accounts_by_id[aid].currency == kpi.currency
        )
        warn = kpi.min_value is not None and value < kpi.min_value - EPS
        kpis_out.append(
            {
                "label": kpi.label,
                "currency": kpi.currency,
                "value": round(value, 2),
                "min": kpi.min_value,
                "warn": warn,
            }
        )

    period_annotations = [
        {"date": ann.date.isoformat(), "text": ann.text, "level": ann.level}
        for ann in list(scenario.annotations) + period_auto
        if period.start <= ann.date <= period.end
    ]
    period_annotations.sort(key=lambda item: (item["date"], 0 if item["level"] == "warn" else 1))

    active_nodes = [
        n for n in nodes.values() if node_in_native[n["id"]] > EPS or node_out_native[n["id"]] > EPS
    ]
    period_view = {
        "id": period.id,
        "label": period.label,
        "start": period.start.isoformat(),
        "end": period.end.isoformat(),
        "columns": columns,
        "nodes": active_nodes,
        "links": links,
        "off_chart": off_chart,
        "balances": {aid: round(val, 2) for aid, val in balances.items() if abs(val) > EPS},
        "totals_by_currency": totals_clean,
        "group_shares_by_currency": shares_by_currency,
        "kpis": kpis_out,
        "annotations": period_annotations,
    }
    return period_view, balances


def build_view_model(doc: FlowsDocument) -> dict[str, Any]:
    accounts_by_id = {acc.id: acc for acc in doc.accounts}
    groups_by_id = {g.id: g for g in doc.groups}
    group_index = {g.id: idx for idx, g in enumerate(doc.groups)}
    periods = resolve_periods(doc)
    lane_order = [acc.id for acc in doc.accounts]

    groups_out = [
        {
            "id": g.id,
            "label": g.label,
            "sub": g.sub,
            "accent": _group_color(g, idx),
        }
        for idx, g in enumerate(doc.groups)
    ]

    scenarios_out: list[dict[str, Any]] = []
    for scenario in doc.scenarios:
        balances = {
            acc.id: float(doc.opening.get(acc.id, 0.0))
            for acc in doc.accounts
            if acc.kind == "asset"
        }
        sorted_transfers = sorted(scenario.transfers, key=lambda tx: tx.date)
        cursor = 0
        period_views: list[dict[str, Any]] = []

        for period in periods:
            while cursor < len(sorted_transfers) and sorted_transfers[cursor].date < period.start:
                _apply_transfer_to_balances(sorted_transfers[cursor], accounts_by_id, balances)
                cursor += 1
            period_txs: list[TransferSpec] = []
            while cursor < len(sorted_transfers) and sorted_transfers[cursor].date <= period.end:
                period_txs.append(sorted_transfers[cursor])
                cursor += 1
            period_view, balances = _build_period_view(
                doc=doc,
                scenario=scenario,
                period=period,
                opening_balances=balances,
                period_transfers=period_txs,
                accounts_by_id=accounts_by_id,
                group_index=group_index,
                groups_by_id=groups_by_id,
            )
            period_views.append(period_view)

        scenarios_out.append(
            {
                "id": scenario.id,
                "label": scenario.label,
                "periods": period_views,
            }
        )

    return {
        "title": doc.title,
        "subtitle": doc.subtitle,
        "locale": doc.locale,
        "start": doc.start.isoformat(),
        "end": doc.end.isoformat(),
        "currencies": {
            code: {"symbol": spec.symbol, "position": spec.position}
            for code, spec in doc.currencies.items()
        },
        "sizing": {"base": doc.sizing.base, "rates": dict(doc.sizing.rates)},
        "groups": groups_out,
        "lane_order": lane_order,
        "scenarios": scenarios_out,
    }
