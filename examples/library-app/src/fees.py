"""Late fee calculation for overdue loans."""

from datetime import date

from loans import Loan

DAILY_LATE_FEE_CENTS = 25
MAX_LATE_FEE_CENTS = 1000
STUDENT_DISCOUNT = 0.5


def late_fee_cents(loan: Loan, today: date, tier: str = "standard") -> int:
    """Fee for an overdue loan, capped at MAX_LATE_FEE_CENTS."""
    overdue = loan.days_overdue(today)
    fee = min(overdue * DAILY_LATE_FEE_CENTS, MAX_LATE_FEE_CENTS)
    if tier == "student":
        fee = int(fee * STUDENT_DISCOUNT)
    return fee
