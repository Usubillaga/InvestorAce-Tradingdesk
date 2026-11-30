import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import scan_watchdog as watchdog


def utc(stamp):
    return datetime.fromisoformat(stamp + "+00:00")


class RecoveryTests(unittest.TestCase):
    def test_market_window_and_grace(self):
        for stamp, expected in [
            ("2026-11-30T07:09", None), ("2026-11-30T07:10", "07:07"),
            ("2026-11-30T21:40", "21:37"), ("2026-11-30T22:01", None),
            ("2026-11-29T10:15", None),
        ]:
            with self.subTest(stamp=stamp):
                slot = watchdog.due_slot("market.yml", utc(stamp))
                self.assertEqual(slot.strftime("%H:%M") if slot else None, expected)

    def test_heat_opening_and_summer_close(self):
        self.assertIsNone(watchdog.due_slot("heat-leaders.yml", utc("2026-11-30T14:32")))
        self.assertEqual(watchdog.due_slot("heat-leaders.yml", utc("2026-11-30T14:34")),
                         utc("2026-11-30T14:30"))
        self.assertIsNone(watchdog.due_slot("heat-leaders.yml", utc("2026-07-06T20:05")))

    def test_recovery_only_once_and_observation_only(self):
        with tempfile.TemporaryDirectory() as path, patch.object(watchdog, "gh") as gh:
            gh.side_effect = [json.dumps({"workflow_runs": []}), ""]
            for _ in range(2):
                watchdog.check("heat-leaders.yml", utc("2026-11-30T15:04"), Path(path))
            self.assertEqual(gh.call_count, 2)
            self.assertEqual(gh.call_args.args[-2:], ("-f", "observe_only=true"))

    def test_existing_native_run_and_skipped_trigger(self):
        for event, conclusion, count in [
            ("schedule", None, 1), ("push", "success", 1),
            ("schedule", "failure", 2),
        ]:
            with self.subTest(event=event), tempfile.TemporaryDirectory() as path, patch.object(watchdog, "gh") as gh:
                gh.side_effect = [json.dumps({"workflow_runs": [dict(event=event, conclusion=conclusion)]}), ""]
                watchdog.check("market.yml", utc("2026-11-30T15:11"), Path(path))
                self.assertEqual(gh.call_count, count)

    def test_chained_run_must_have_fetched_quotes(self):
        for status, count in [("success", 2), ("skipped", 3)]:
            with self.subTest(status=status), tempfile.TemporaryDirectory() as path, patch.object(watchdog, "gh") as gh:
                run = dict(id=1, run_attempt=1, event="workflow_run", conclusion="success")
                gh.side_effect = [json.dumps({"workflow_runs": [run]}),
                                  json.dumps({"jobs": [dict(name="quotes", conclusion=status)]}), ""]
                watchdog.check("market.yml", utc("2026-11-30T15:11"), Path(path))
                self.assertEqual(gh.call_count, count)
