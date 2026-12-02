"""Reminder messages for members with due or overdue loans."""

from datetime import date

from loans import Loan


def reminder_message(loan: Loan, today: date) -> str:
    overdue = loan.days_overdue(today)
    if overdue:
        return f"Your loan of {loan.isbn} is {overdue} day(s) overdue."
    days_left = (loan.due_date - today).days
    return f"Your loan of {loan.isbn} is due in {days_left} day(s)."
