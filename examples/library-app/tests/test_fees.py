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
