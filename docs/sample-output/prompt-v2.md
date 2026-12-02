You are working on the library-app repository.

Task: Late fees for student members should be capped at half the normal maximum

Rules:
- Change only what the task requires.
- Keep the existing tests passing and add a test for the new behaviour.
- If the context below is not enough to do the task safely, say what is missing instead of guessing.

Context files (selected by context-lab; other files exist but were not included):

### README.md

```
# Library App (synthetic)

A small, made-up library management service used as a test corpus for
context-lab. It is intentionally simple and is not a real product.

Modules: books (catalogue), members, loans (checkout and return), fees
(late fees), notifications (reminder messages) and search.
```

### docs/fees.md

```
# Late fees

Loans are due 21 days after checkout. Each day overdue adds a late fee of
25 cents, up to a maximum of 10 dollars per loan. Student members pay half.
Fees are calculated when the book is returned, or on request for loans that
are still out. Staff members pay the standard rate.
```

### src/fees.py

```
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
```

### tests/test_fees.py

```
import unittest
from datetime import date

from fees import MAX_LATE_FEE_CENTS, late_fee_cents
from loans import Loan


class LateFeeTests(unittest.TestCase):
    def test_no_fee_before_due_date(self):
        loan = Loan("isbn-1", "m-1", date(2026, 1, 1))
        self.assertEqual(late_fee_cents(loan, date(2026, 1, 10)), 0)

    def test_fee_is_capped(self):
        loan = Loan("isbn-1", "m-1", date(2025, 1, 1))
        self.assertEqual(late_fee_cents(loan, date(2026, 1, 1)), MAX_LATE_FEE_CENTS)

    def test_student_discount(self):
        loan = Loan("isbn-1", "m-1", date(2026, 1, 1))
        self.assertEqual(late_fee_cents(loan, date(2026, 1, 26), tier="student"), 50)
```

### src/members.py

```
"""Library members and membership tiers."""

from dataclasses import dataclass

TIER_LOAN_LIMITS = {"standard": 5, "student": 8, "staff": 12}


@dataclass
class Member:
    member_id: str
    name: str
    tier: str = "standard"

    def loan_limit(self) -> int:
        return TIER_LOAN_LIMITS[self.tier]
```

### CHANGELOG.md

```
# Changelog

- 0.3: search is accent-insensitive
- 0.2: student discount on late fees
- 0.1: books, members, loans
```

### docs/architecture.md

```
# Architecture

Each module in src/ owns one concept. Loans depend on nothing; fees and
notifications read loans; search reads books through the text utilities.
There is no database: everything is in memory, which keeps the example small.
```

