import unittest
from datetime import date

from ctriage.dates import plus_work_days, reference_dates


class ReferenceDates(unittest.TestCase):
    def test_30_calendar_days_over_month_end(self):
        self.assertEqual(reference_dates("2026-01-15")["plus_30_calendar_days"], "2026-02-14")
        self.assertEqual(reference_dates("2026-03-03")["plus_30_calendar_days"], "2026-04-02")

    def test_5_work_days_from_thursday(self):
        self.assertEqual(plus_work_days(date(2026, 3, 5), 5), date(2026, 3, 12))

    def test_5_work_days_from_friday(self):
        self.assertEqual(plus_work_days(date(2026, 3, 6), 5), date(2026, 3, 13))

    def test_5_work_days_from_saturday(self):
        self.assertEqual(plus_work_days(date(2026, 3, 7), 5), date(2026, 3, 13))

    def test_leap_day(self):
        r = reference_dates("2028-02-29")
        self.assertEqual(r["plus_30_calendar_days"], "2028-03-30")
        self.assertEqual(r["plus_5_work_days"], "2028-03-07")
        self.assertEqual(reference_dates("2028-02-15")["plus_30_calendar_days"], "2028-03-16")


if __name__ == "__main__":
    unittest.main()
