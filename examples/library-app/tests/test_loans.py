import unittest
from datetime import date

from loans import LOAN_PERIOD_DAYS, Loan


class LoanTests(unittest.TestCase):
    def test_due_date(self):
        loan = Loan("isbn-1", "m-1", date(2026, 1, 1))
        self.assertEqual((loan.due_date - loan.checked_out).days, LOAN_PERIOD_DAYS)

    def test_cannot_return_twice(self):
        loan = Loan("isbn-1", "m-1", date(2026, 1, 1))
        loan.return_book(date(2026, 1, 5))
        with self.assertRaises(ValueError):
            loan.return_book(date(2026, 1, 6))
