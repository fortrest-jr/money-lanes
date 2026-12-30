"""Simplified daily cash-flow simulator; adapt it to your own banks' rules."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from moneylanes.sim.checks import CheckViolation, evaluate_min_balances
from moneylanes.sim.model import Account, Recurring, Scenario, Transfer


@dataclass(frozen=True)
class SimResult:
    scenario: Scenario
    transfers: tuple[Transfer, ...]
    interest_accounts: tuple[Account, ...]
    daily_balances: dict[date, dict[str, float]]
    ending_balances: dict[str, float]
    interest_earned: dict[str, float]
    uncapitalized_interest: dict[str, float]
    violations: tuple[CheckViolation, ...]
    overdrafts: tuple[tuple[date, str, float], ...]


def _expand_events(scenario: Scenario) -> list[Transfer]:
    expanded: list[Transfer] = []
    for event in scenario.events:
        if isinstance(event, Recurring):
            expanded.extend(event.expand())
        else:
            expanded.append(event)
    return [tx for tx in expanded if scenario.start <= tx.date <= scenario.end]


def _interest_account_id(currency: str) -> str:
    return f"interest_{currency.lower()}"


def run(scenario: Scenario) -> SimResult:
    if scenario.start > scenario.end:
        raise ValueError(f"Scenario '{scenario.id}': start is after end")
    accounts_by_id = {acc.id: acc for acc in scenario.accounts}
    for aid, val in scenario.opening.items():
        if aid not in accounts_by_id:
            raise ValueError(
                f"Scenario '{scenario.id}': opening references unknown account '{aid}'"
            )
        if accounts_by_id[aid].kind != "asset":
            raise ValueError(
                f"Scenario '{scenario.id}': opening only applies to asset account '{aid}'"
            )
        if val < 0 and not accounts_by_id[aid].allow_negative:
            raise ValueError(
                f"Scenario '{scenario.id}': opening balance for '{aid}' cannot be negative"
            )

    events_by_date: dict[date, list[Transfer]] = defaultdict(list)
    for tx in _expand_events(scenario):
        if tx.from_ not in accounts_by_id:
            raise ValueError(f"Scenario '{scenario.id}': unknown source account '{tx.from_}'")
        if tx.to not in accounts_by_id:
            raise ValueError(f"Scenario '{scenario.id}': unknown target account '{tx.to}'")
        events_by_date[tx.date].append(tx)

    balances = {
        acc.id: float(scenario.opening.get(acc.id, 0.0))
        for acc in scenario.accounts
        if acc.kind == "asset"
    }
    accrued = {acc.id: 0.0 for acc in scenario.accounts if acc.kind == "asset"}
    interest_earned: dict[str, float] = defaultdict(float)
    emitted_transfers: list[Transfer] = []
    daily_balances: dict[date, dict[str, float]] = {}
    overdrafts: list[tuple[date, str, float]] = []
    created_interest_accounts: dict[str, Account] = {}

    day = scenario.start
    while day <= scenario.end:
        if day > scenario.start and day.day == 1:
            for acc in scenario.accounts:
                if acc.kind != "asset" or acc.capitalization != "monthly":
                    continue
                payout = round(accrued[acc.id], 2)
                if payout <= 0.0:
                    continue
                accrued[acc.id] -= payout
                int_id = _interest_account_id(acc.currency)
                if int_id not in created_interest_accounts:
                    created_interest_accounts[int_id] = Account(
                        id=int_id,
                        label=f"Interest ({acc.currency})",
                        group="income",
                        currency=acc.currency,
                        kind="income",
                    )
                emitted_transfers.append(
                    Transfer(
                        date=day,
                        from_=int_id,
                        to=acc.id,
                        amount=payout,
                        note=f"Monthly interest: {acc.label}",
                    )
                )
                balances[acc.id] += payout
                interest_earned[acc.currency] += payout

        for tx in events_by_date.get(day, ()):
            src = accounts_by_id[tx.from_]
            dst = accounts_by_id[tx.to]
            if src.currency != dst.currency and tx.to_amount is None:
                raise ValueError(
                    f"Scenario '{scenario.id}': cross-currency transfer "
                    f"{src.id}->{dst.id} requires to_amount"
                )
            if src.kind == "asset":
                balances[src.id] -= tx.amount
                if balances[src.id] < -1e-9 and not src.allow_negative:
                    overdrafts.append((day, src.id, round(balances[src.id], 2)))
            if dst.kind == "asset":
                incoming = tx.to_amount if tx.to_amount is not None else tx.amount
                balances[dst.id] += incoming
            emitted_transfers.append(tx)

        daily_balances[day] = dict(balances)

        for acc in scenario.accounts:
            if acc.kind == "asset" and acc.annual_rate > 0 and balances[acc.id] > 0:
                accrued[acc.id] += balances[acc.id] * (acc.annual_rate / 365.0)

        day += timedelta(days=1)

    violations = tuple(evaluate_min_balances(scenario.checks, scenario.accounts, daily_balances))
    return SimResult(
        scenario=scenario,
        transfers=tuple(emitted_transfers),
        interest_accounts=tuple(created_interest_accounts.values()),
        daily_balances=daily_balances,
        ending_balances={aid: round(val, 2) for aid, val in balances.items()},
        interest_earned={cur: round(val, 2) for cur, val in interest_earned.items()},
        uncapitalized_interest={aid: round(val, 2) for aid, val in accrued.items() if val > 0.005},
        violations=violations,
        overdrafts=tuple(overdrafts),
    )
