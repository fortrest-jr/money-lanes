import calendar
from dataclasses import dataclass
from datetime import date

VALID_KINDS = frozenset({"asset", "income", "expense"})
VALID_CAP_MODES = frozenset({"monthly", "none"})


@dataclass(frozen=True)
class Account:
    id: str
    label: str
    group: str
    currency: str
    kind: str = "asset"
    annual_rate: float = 0.0
    capitalization: str = "monthly"
    allow_negative: bool = False
    color: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in VALID_KINDS:
            raise ValueError(f"Account '{self.id}': invalid kind '{self.kind}'")
        if self.capitalization not in VALID_CAP_MODES:
            raise ValueError(f"Account '{self.id}': invalid capitalization '{self.capitalization}'")
        if self.annual_rate < 0:
            raise ValueError(f"Account '{self.id}': annual_rate cannot be negative")


@dataclass(frozen=True)
class Transfer:
    date: date
    from_: str
    to: str
    amount: float
    to_amount: float | None = None
    note: str = ""

    def __post_init__(self) -> None:
        if self.amount <= 0:
            raise ValueError(f"Transfer amount must be positive, got {self.amount}")
        if self.to_amount is not None and self.to_amount <= 0:
            raise ValueError(f"Transfer to_amount must be positive, got {self.to_amount}")
        if self.from_ == self.to:
            raise ValueError(f"Transfer source and target cannot be identical ('{self.from_}')")


@dataclass(frozen=True)
class Recurring:
    day_of_month: int
    from_: str
    to: str
    amount: float
    start: date
    end: date
    note: str = ""
    to_amount: float | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.day_of_month <= 31:
            raise ValueError(f"day_of_month must be in 1..31, got {self.day_of_month}")
        if self.start > self.end:
            raise ValueError(f"Recurring start ({self.start}) is after end ({self.end})")
        if self.amount <= 0:
            raise ValueError(f"Recurring amount must be positive, got {self.amount}")

    def expand(self) -> list[Transfer]:
        events: list[Transfer] = []
        year = self.start.year
        month = self.start.month
        while (year, month) <= (self.end.year, self.end.month):
            last_day = calendar.monthrange(year, month)[1]
            tx_date = date(year, month, min(self.day_of_month, last_day))
            if self.start <= tx_date <= self.end:
                events.append(
                    Transfer(
                        date=tx_date,
                        from_=self.from_,
                        to=self.to,
                        amount=self.amount,
                        to_amount=self.to_amount,
                        note=self.note,
                    )
                )
            if month == 12:
                year += 1
                month = 1
            else:
                month += 1
        return events


@dataclass(frozen=True)
class MinBalance:
    label: str
    currency: str
    min_value: float
    accounts: tuple[str, ...] = ()
    groups: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.accounts and not self.groups:
            raise ValueError(f"MinBalance '{self.label}' must specify accounts or groups")


@dataclass(frozen=True)
class Annotation:
    date: date
    text: str
    level: str = "info"


@dataclass(frozen=True)
class Scenario:
    id: str
    label: str
    accounts: tuple[Account, ...]
    opening: dict[str, float]
    events: tuple[Transfer | Recurring, ...]
    start: date
    end: date
    checks: tuple[MinBalance, ...] = ()
    annotations: tuple[Annotation, ...] = ()
