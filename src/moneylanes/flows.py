import calendar
import json
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

VALID_KINDS = frozenset({"asset", "income", "expense"})
VALID_POSITIONS = frozenset({"prefix", "suffix"})
VALID_LEVELS = frozenset({"info", "warn"})


@dataclass(frozen=True)
class CurrencySpec:
    code: str
    symbol: str
    position: str = "suffix"


@dataclass(frozen=True)
class SizingConfig:
    base: str
    rates: dict[str, float]

    def rate_for(self, currency: str) -> float:
        if currency == self.base:
            return 1.0
        return self.rates[currency]


@dataclass(frozen=True)
class GroupSpec:
    id: str
    label: str
    sub: str = ""


@dataclass(frozen=True)
class AccountSpec:
    id: str
    label: str
    group: str
    currency: str
    kind: str = "asset"
    color: str | None = None
    allow_negative: bool = False


@dataclass(frozen=True)
class PeriodSpec:
    id: str
    label: str
    start: date
    end: date


@dataclass(frozen=True)
class KpiSpec:
    label: str
    currency: str
    accounts: tuple[str, ...] = ()
    groups: tuple[str, ...] = ()
    min_value: float | None = None


@dataclass(frozen=True)
class TransferSpec:
    date: date
    from_id: str
    to_id: str
    amount: float
    to_amount: float | None = None
    note: str = ""


@dataclass(frozen=True)
class AnnotationSpec:
    date: date
    text: str
    level: str = "info"


@dataclass(frozen=True)
class ScenarioSpec:
    id: str
    label: str
    transfers: tuple[TransferSpec, ...]
    annotations: tuple[AnnotationSpec, ...] = ()


@dataclass(frozen=True)
class FlowsDocument:
    title: str
    subtitle: str
    locale: str
    start: date
    end: date
    currencies: dict[str, CurrencySpec]
    sizing: SizingConfig
    groups: tuple[GroupSpec, ...]
    accounts: tuple[AccountSpec, ...]
    opening: dict[str, float]
    periods: str | tuple[PeriodSpec, ...]
    max_columns: int
    kpis: tuple[KpiSpec, ...]
    scenarios: tuple[ScenarioSpec, ...]


def _require_str(mapping: dict[str, Any], key: str, context: str) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}: '{key}' must be a non-empty string")
    return value.strip()


def _parse_date(value: Any, field_name: str, context: str) -> date:
    if not isinstance(value, str):
        raise ValueError(f"{context}: '{field_name}' must be an ISO date string (YYYY-MM-DD)")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{context}: invalid date '{value}' in '{field_name}'") from exc


def _parse_finite_number(value: Any, field_name: str, context: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{context}: '{field_name}' must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{context}: '{field_name}' must be finite")
    return number


def _parse_currencies(raw: Any) -> dict[str, CurrencySpec]:
    if not isinstance(raw, dict) or not raw:
        raise ValueError("currencies must be a non-empty object")
    parsed: dict[str, CurrencySpec] = {}
    for code, spec in raw.items():
        if not isinstance(code, str) or not code.strip():
            raise ValueError("currency code must be a non-empty string")
        if not isinstance(spec, dict):
            raise ValueError(f"currency '{code}' must be an object")
        symbol = _require_str(spec, "symbol", f"currency '{code}'")
        position = spec.get("position", "suffix")
        if position not in VALID_POSITIONS:
            raise ValueError(f"currency '{code}': position must be 'prefix' or 'suffix'")
        parsed[code] = CurrencySpec(code=code, symbol=symbol, position=position)
    return parsed


def _parse_sizing(raw: Any, currencies: dict[str, CurrencySpec]) -> SizingConfig:
    if not isinstance(raw, dict):
        raise ValueError("sizing must be an object")
    base = _require_str(raw, "base", "sizing")
    if base not in currencies:
        raise ValueError(f"sizing.base references unknown currency '{base}'")
    raw_rates = raw.get("rates", {})
    if not isinstance(raw_rates, dict):
        raise ValueError("sizing.rates must be an object")
    rates: dict[str, float] = {}
    for code, val in raw_rates.items():
        if code not in currencies:
            raise ValueError(f"sizing.rates references unknown currency '{code}'")
        rate = _parse_finite_number(val, code, "sizing.rates")
        if rate <= 0:
            raise ValueError(f"sizing.rates.{code} must be positive")
        rates[code] = rate
    for code in currencies:
        if code != base and code not in rates:
            raise ValueError(f"sizing.rates is missing a conversion rate for '{code}' -> '{base}'")
    return SizingConfig(base=base, rates=rates)


def _parse_groups(raw: Any) -> tuple[GroupSpec, ...]:
    if not isinstance(raw, list) or not raw:
        raise ValueError("groups must be a non-empty list")
    groups: list[GroupSpec] = []
    seen: set[str] = set()
    for idx, item in enumerate(raw):
        ctx = f"groups[{idx}]"
        if not isinstance(item, dict):
            raise ValueError(f"{ctx} must be an object")
        gid = _require_str(item, "id", ctx)
        if gid in seen:
            raise ValueError(f"{ctx}: duplicate group id '{gid}'")
        seen.add(gid)
        label = _require_str(item, "label", ctx)
        sub = str(item.get("sub", ""))
        groups.append(GroupSpec(id=gid, label=label, sub=sub))
    return tuple(groups)


def _parse_accounts(
    raw: Any,
    group_ids: set[str],
    currencies: dict[str, CurrencySpec],
) -> tuple[AccountSpec, ...]:
    if not isinstance(raw, list) or not raw:
        raise ValueError("accounts must be a non-empty list")
    accounts: list[AccountSpec] = []
    seen: set[str] = set()
    for idx, item in enumerate(raw):
        ctx = f"accounts[{idx}]"
        if not isinstance(item, dict):
            raise ValueError(f"{ctx} must be an object")
        aid = _require_str(item, "id", ctx)
        if aid in seen:
            raise ValueError(f"{ctx}: duplicate account id '{aid}'")
        seen.add(aid)
        label = _require_str(item, "label", ctx)
        group = _require_str(item, "group", ctx)
        if group not in group_ids:
            raise ValueError(f"{ctx}: account '{aid}' references unknown group '{group}'")
        currency = _require_str(item, "currency", ctx)
        if currency not in currencies:
            raise ValueError(f"{ctx}: account '{aid}' references unknown currency '{currency}'")
        kind = item.get("kind", "asset")
        if kind not in VALID_KINDS:
            raise ValueError(
                f"{ctx}: account '{aid}' has invalid kind '{kind}' "
                "(expected asset, income, or expense)"
            )
        color_raw = item.get("color")
        color = str(color_raw) if isinstance(color_raw, str) and color_raw.strip() else None
        allow_negative = bool(item.get("allow_negative", False))
        accounts.append(
            AccountSpec(
                id=aid,
                label=label,
                group=group,
                currency=currency,
                kind=kind,
                color=color,
                allow_negative=allow_negative,
            )
        )
    return tuple(accounts)


def _parse_opening(raw: Any, accounts_by_id: dict[str, AccountSpec]) -> dict[str, float]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("opening must be an object")
    opening: dict[str, float] = {}
    for aid, val in raw.items():
        if aid not in accounts_by_id:
            raise ValueError(f"opening references unknown account '{aid}'")
        account = accounts_by_id[aid]
        if account.kind != "asset":
            raise ValueError(
                f"opening balance is only allowed for asset accounts, not '{aid}' ({account.kind})"
            )
        opening[aid] = _parse_finite_number(val, aid, "opening")
    return opening


def _parse_periods(raw: Any, start: date, end: date) -> str | tuple[PeriodSpec, ...]:
    if raw is None or raw == "monthly":
        return "monthly"
    if not isinstance(raw, list) or not raw:
        raise ValueError("periods must be 'monthly' or a non-empty list of period objects")
    periods: list[PeriodSpec] = []
    seen: set[str] = set()
    for idx, item in enumerate(raw):
        ctx = f"periods[{idx}]"
        if not isinstance(item, dict):
            raise ValueError(f"{ctx} must be an object")
        pid = _require_str(item, "id", ctx)
        if pid in seen:
            raise ValueError(f"{ctx}: duplicate period id '{pid}'")
        seen.add(pid)
        label = _require_str(item, "label", ctx)
        p_start = _parse_date(item.get("start"), "start", ctx)
        p_end = _parse_date(item.get("end"), "end", ctx)
        if p_start > p_end:
            raise ValueError(f"{ctx}: start ({p_start}) is after end ({p_end})")
        if p_start < start or p_end > end:
            raise ValueError(
                f"{ctx}: range {p_start}..{p_end} lies outside document range {start}..{end}"
            )
        periods.append(PeriodSpec(id=pid, label=label, start=p_start, end=p_end))
    return tuple(periods)


def _parse_kpis(
    raw: Any,
    accounts_by_id: dict[str, AccountSpec],
    group_ids: set[str],
    currencies: dict[str, CurrencySpec],
) -> tuple[KpiSpec, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ValueError("kpis must be a list")
    kpis: list[KpiSpec] = []
    for idx, item in enumerate(raw):
        ctx = f"kpis[{idx}]"
        if not isinstance(item, dict):
            raise ValueError(f"{ctx} must be an object")
        label = _require_str(item, "label", ctx)
        currency = _require_str(item, "currency", ctx)
        if currency not in currencies:
            raise ValueError(f"{ctx}: unknown currency '{currency}'")
        raw_accounts = item.get("accounts", [])
        raw_groups = item.get("groups", [])
        if not isinstance(raw_accounts, list) or not isinstance(raw_groups, list):
            raise ValueError(f"{ctx}: 'accounts' and 'groups' must be lists")
        for aid in raw_accounts:
            if aid not in accounts_by_id:
                raise ValueError(f"{ctx}: unknown account '{aid}'")
        for gid in raw_groups:
            if gid not in group_ids:
                raise ValueError(f"{ctx}: unknown group '{gid}'")
        if not raw_accounts and not raw_groups:
            raise ValueError(f"{ctx}: specify at least one account or group")
        min_raw = item.get("min")
        min_val = None if min_raw is None else _parse_finite_number(min_raw, "min", ctx)
        kpis.append(
            KpiSpec(
                label=label,
                currency=currency,
                accounts=tuple(raw_accounts),
                groups=tuple(raw_groups),
                min_value=min_val,
            )
        )
    return tuple(kpis)


def _parse_transfer(
    raw: Any,
    ctx: str,
    accounts_by_id: dict[str, AccountSpec],
    doc_start: date,
    doc_end: date,
) -> TransferSpec:
    if not isinstance(raw, dict):
        raise ValueError(f"{ctx} must be an object")
    tx_date = _parse_date(raw.get("date"), "date", ctx)
    if tx_date < doc_start or tx_date > doc_end:
        raise ValueError(f"{ctx}: date {tx_date} is outside document range {doc_start}..{doc_end}")
    from_id = _require_str(raw, "from", ctx)
    to_id = _require_str(raw, "to", ctx)
    if from_id not in accounts_by_id:
        raise ValueError(f"{ctx}: unknown source account '{from_id}'")
    if to_id not in accounts_by_id:
        raise ValueError(f"{ctx}: unknown target account '{to_id}'")
    if from_id == to_id:
        raise ValueError(f"{ctx}: source and target account cannot be identical ('{from_id}')")
    amount = _parse_finite_number(raw.get("amount"), "amount", ctx)
    if amount <= 0:
        raise ValueError(f"{ctx}: amount must be positive, got {amount}")
    src = accounts_by_id[from_id]
    dst = accounts_by_id[to_id]
    raw_to_amount = raw.get("to_amount")
    if src.currency != dst.currency:
        if raw_to_amount is None:
            raise ValueError(
                f"{ctx}: cross-currency transfer ({src.currency} -> {dst.currency}) "
                "requires 'to_amount'"
            )
        to_amount = _parse_finite_number(raw_to_amount, "to_amount", ctx)
        if to_amount <= 0:
            raise ValueError(f"{ctx}: 'to_amount' must be positive, got {to_amount}")
    else:
        if raw_to_amount is None:
            to_amount = None
        else:
            parsed_to = _parse_finite_number(raw_to_amount, "to_amount", ctx)
            if not math.isclose(parsed_to, amount, rel_tol=0.0, abs_tol=1e-9):
                raise ValueError(
                    f"{ctx}: same-currency transfer ({src.currency}) has mismatched "
                    f"to_amount ({parsed_to} != {amount})"
                )
            to_amount = None
    note = str(raw.get("note", ""))
    return TransferSpec(
        date=tx_date,
        from_id=from_id,
        to_id=to_id,
        amount=amount,
        to_amount=to_amount,
        note=note,
    )


def _parse_annotations(raw: Any, ctx: str) -> tuple[AnnotationSpec, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ValueError(f"{ctx}.annotations must be a list")
    items: list[AnnotationSpec] = []
    for idx, entry in enumerate(raw):
        actx = f"{ctx}.annotations[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{actx} must be an object")
        a_date = _parse_date(entry.get("date"), "date", actx)
        text = _require_str(entry, "text", actx)
        level = entry.get("level", "info")
        if level not in VALID_LEVELS:
            raise ValueError(f"{actx}: level must be 'info' or 'warn'")
        items.append(AnnotationSpec(date=a_date, text=text, level=level))
    return tuple(items)


def _parse_scenarios(
    raw: Any,
    accounts_by_id: dict[str, AccountSpec],
    doc_start: date,
    doc_end: date,
) -> tuple[ScenarioSpec, ...]:
    if not isinstance(raw, list) or not raw:
        raise ValueError("scenarios must be a non-empty list")
    scenarios: list[ScenarioSpec] = []
    seen: set[str] = set()
    for idx, item in enumerate(raw):
        ctx = f"scenarios[{idx}]"
        if not isinstance(item, dict):
            raise ValueError(f"{ctx} must be an object")
        sid = _require_str(item, "id", ctx)
        if sid in seen:
            raise ValueError(f"{ctx}: duplicate scenario id '{sid}'")
        seen.add(sid)
        label = _require_str(item, "label", ctx)
        raw_transfers = item.get("transfers", [])
        if not isinstance(raw_transfers, list):
            raise ValueError(f"{ctx}.transfers must be a list")
        transfers = tuple(
            _parse_transfer(tx, f"{ctx}.transfers[{t_idx}]", accounts_by_id, doc_start, doc_end)
            for t_idx, tx in enumerate(raw_transfers)
        )
        annotations = _parse_annotations(item.get("annotations"), ctx)
        scenarios.append(
            ScenarioSpec(
                id=sid,
                label=label,
                transfers=transfers,
                annotations=annotations,
            )
        )
    return tuple(scenarios)


def parse_flows(raw: Any) -> FlowsDocument:
    if not isinstance(raw, dict):
        raise ValueError("flows document root must be a JSON object")
    title = _require_str(raw, "title", "root")
    subtitle = str(raw.get("subtitle", ""))
    locale = raw.get("locale", "en")
    if not isinstance(locale, str) or not locale.strip():
        raise ValueError("root: 'locale' must be a non-empty string")
    start = _parse_date(raw.get("start"), "start", "root")
    end = _parse_date(raw.get("end"), "end", "root")
    if start > end:
        raise ValueError(f"root: start ({start}) is after end ({end})")
    currencies = _parse_currencies(raw.get("currencies"))
    sizing = _parse_sizing(raw.get("sizing"), currencies)
    groups = _parse_groups(raw.get("groups"))
    group_ids = {g.id for g in groups}
    accounts = _parse_accounts(raw.get("accounts"), group_ids, currencies)
    accounts_by_id = {a.id: a for a in accounts}
    opening = _parse_opening(raw.get("opening"), accounts_by_id)
    periods = _parse_periods(raw.get("periods"), start, end)
    max_columns_raw = raw.get("max_columns", 7)
    if (
        isinstance(max_columns_raw, bool)
        or not isinstance(max_columns_raw, int)
        or max_columns_raw < 1
    ):
        raise ValueError("root: 'max_columns' must be a positive integer")
    kpis = _parse_kpis(raw.get("kpis"), accounts_by_id, group_ids, currencies)
    scenarios = _parse_scenarios(raw.get("scenarios"), accounts_by_id, start, end)
    return FlowsDocument(
        title=title,
        subtitle=subtitle,
        locale=locale.strip(),
        start=start,
        end=end,
        currencies=currencies,
        sizing=sizing,
        groups=groups,
        accounts=accounts,
        opening=opening,
        periods=periods,
        max_columns=max_columns_raw,
        kpis=kpis,
        scenarios=scenarios,
    )


def load_flows(path: Path) -> FlowsDocument:
    content = Path(path).read_text(encoding="utf-8")
    try:
        raw = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    return parse_flows(raw)


def resolve_periods(doc: FlowsDocument) -> list[PeriodSpec]:
    if not isinstance(doc.periods, str):
        return list(doc.periods)
    periods: list[PeriodSpec] = []
    cursor = date(doc.start.year, doc.start.month, 1)
    while cursor <= doc.end:
        last_day = calendar.monthrange(cursor.year, cursor.month)[1]
        month_end = date(cursor.year, cursor.month, last_day)
        p_start = max(cursor, doc.start)
        p_end = min(month_end, doc.end)
        pid = f"{cursor.year:04d}-{cursor.month:02d}"
        periods.append(PeriodSpec(id=pid, label=pid, start=p_start, end=p_end))
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    return periods
