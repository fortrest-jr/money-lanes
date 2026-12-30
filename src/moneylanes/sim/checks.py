from dataclasses import dataclass
from datetime import date

from moneylanes.sim.model import Account, MinBalance


@dataclass(frozen=True)
class CheckViolation:
    label: str
    currency: str
    min_value: float
    min_seen: float
    first_date: date


def evaluate_min_balances(
    checks: tuple[MinBalance, ...],
    accounts: tuple[Account, ...],
    daily_balances: dict[date, dict[str, float]],
) -> list[CheckViolation]:
    accounts_by_id = {acc.id: acc for acc in accounts}
    violations: list[CheckViolation] = []
    ordered_dates = sorted(daily_balances.keys())
    for check in checks:
        matched_ids = set(check.accounts)
        for acc in accounts:
            if acc.kind == "asset" and acc.group in check.groups:
                matched_ids.add(acc.id)
        eligible = [
            aid
            for aid in matched_ids
            if aid in accounts_by_id
            and accounts_by_id[aid].kind == "asset"
            and accounts_by_id[aid].currency == check.currency
        ]
        first_date: date | None = None
        min_seen = float("inf")
        for day in ordered_dates:
            day_bals = daily_balances[day]
            total = sum(day_bals.get(aid, 0.0) for aid in eligible)
            if total < min_seen:
                min_seen = total
            if total < check.min_value - 1e-9 and first_date is None:
                first_date = day
        if first_date is not None:
            violations.append(
                CheckViolation(
                    label=check.label,
                    currency=check.currency,
                    min_value=check.min_value,
                    min_seen=round(min_seen, 2),
                    first_date=first_date,
                )
            )
    return violations
