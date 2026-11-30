import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from zoneinfo import ZoneInfo

from observe_heat import observation


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, 15, tzinfo=timezone.utc)
        self.ny = ZoneInfo("America/New_York")
        self.calendar = Mock()
        self.calendar.session_open.return_value = self.now - timedelta(minutes=30)
        self.calendar.session_close.return_value = self.now + timedelta(hours=6)

    def test_verified_reading_with_freshness_cutoff(self):
        read = Mock(return_value={"heat": 17.5, "as_of": self.now.isoformat()})
        self.assertEqual(json.loads(observation(self.now, self.calendar, self.ny, read))["heat"], 17.5)
        read.assert_called_once_with("2026-11-30", intraday_at=self.now, since=self.now - timedelta(minutes=20))

    def test_missing_fresh_reading_fails(self):
        with self.assertRaisesRegex(ValueError, "No verified"):
            observation(self.now, self.calendar, self.ny, Mock(return_value=None))

    def test_holiday_and_early_close(self):
        read = Mock()
        self.calendar.is_session.return_value = False
        observation(self.now, self.calendar, self.ny, read)
        self.calendar.is_session.return_value = True
        self.calendar.session_close.return_value = self.now
        observation(self.now, self.calendar, self.ny, read)
        read.assert_not_called()
