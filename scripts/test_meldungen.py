"""Störungsmeldungen (meldungen.py)."""
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

import meldungen

TUESDAY = datetime(2026, 12, 8, 10, 0, tzinfo=ZoneInfo("Europe/Vienna"))


def week(state="ok", message="", days=None, **extra):
    return {"weekStart": "2026-12-07", "restaurants": [
        {"id": "kantine", "name": "ÖHV Kantine", "days": {"2026-12-07": []}, "import": {"state": "error", "message": "ValueError: x"}},
        {"id": "lana", "name": "Pizzeria Lana", "url": "https://lana", "days": days if days is not None else {"2026-12-07": [{"name": "x"}]},
         "import": {"state": state, "message": message}, **extra}]}


class Problems(unittest.TestCase):
    def test_reader_errors_are_reported_but_never_the_canteen(self):
        found = meldungen.problems(week("error", "ValueError: Lana: Wochenkarte nicht sicher gelesen"), TUESDAY)
        self.assertEqual(list(found), ["lana"])

    def test_network_errors_stay_silent(self):
        self.assertEqual(meldungen.problems(week("error", "ConnectionError: weg"), TUESDAY), {})

    def test_stale_undated_card_is_reported(self):
        found = meldungen.problems(week(menuHintState="stale", menuHint="seit 2.12. unverändert"), TUESDAY)
        self.assertIn("lana", found)

    def test_empty_week_is_reported_from_tuesday(self):
        empty = week(days={"2026-12-07": [], "2026-12-08": []})
        self.assertIn("lana", meldungen.problems(empty, TUESDAY))
        self.assertEqual(meldungen.problems(empty, TUESDAY.replace(day=7)), {})


if __name__ == "__main__":
    unittest.main()
