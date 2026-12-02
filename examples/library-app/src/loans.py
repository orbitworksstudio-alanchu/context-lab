"""Checking books out and returning them."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

LOAN_PERIOD_DAYS = 21


@dataclass
class Loan:
    isbn: str
    member_id: str
    checked_out: date
    returned: Optional[date] = None

    @property
    def due_date(self) -> date:
        return self.checked_out + timedelta(days=LOAN_PERIOD_DAYS)

    def days_overdue(self, today: date) -> int:
        end = self.returned or today
        return max(0, (end - self.due_date).days)

    def return_book(self, when: date) -> None:
        if self.returned is not None:
            raise ValueError("loan already returned")
        self.returned = when
