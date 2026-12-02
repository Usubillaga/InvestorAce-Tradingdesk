import fcntl
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import scan_watchdog as wd


def utc(stamp):
    return datetime.fromisoformat(stamp + "+00:00")


class CalendarTests(unittest.TestCase):
    def test_calendar_and_native_cron_intersection(self):
        for workflow, stamp, expected in [
            (wd.MARKET, "2026-11-30T07:10", None),  # Xetra still closed
            (wd.MARKET, "2026-11-30T08:09", None),
            (wd.MARKET, "2026-11-30T08:10", "08:07"),
            (wd.HEAT, "2026-11-30T14:32", None),
            (wd.HEAT, "2026-11-30T14:33", "14:30"),
            (wd.HEAT, "2026-07-06T13:33", "13:30"),
            (wd.HEAT, "2026-07-06T20:00", None),
            (wd.HEAT, "2026-11-26T15:15", None),  # Thanksgiving
            (wd.MARKET, "2026-11-26T15:15", "15:07"),  # Xetra open
            (wd.MARKET, "2026-11-26T17:15", None),
            (wd.HEAT, "2026-11-27T17:59", "17:50"),
            (wd.MARKET, "2026-11-27T17:59", "17:37"),
            (wd.HEAT, "2026-11-27T18:00", None),
            (wd.MARKET, "2026-11-27T18:00", None),
            (wd.MARKET, "2026-12-25T15:15", None),
            (wd.HEAT, "2026-11-29T15:15", None),
            (wd.HEAT, "2026-11-30T15:11", None),  # no previous-slot spill
        ]:
            with self.subTest(stamp=stamp, workflow=workflow):
                slot = wd.due_slot(workflow, utc(stamp))
                self.assertEqual(slot.strftime("%H:%M") if slot else None, expected)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        mock = patch.object(wd, "api", side_effect=self.api)
        mock.start()
        self.addCleanup(mock.stop)
        self.runs = {}
        self.jobs = {}
        self.posts = []
        self.timeout = False

    def add_run(self, rid, result=None, event="schedule", jobs=None):
        self.runs[rid] = dict(id=rid, run_attempt=1, event=event,
                              status="completed" if result else "queued", conclusion=result)
        self.jobs[rid] = jobs if jobs is not None else [
            dict(name="observation", conclusion="success", steps=[
                dict(name="Verified intraday reading", conclusion="success")])]

    def api(self, endpoint, *args):
        if endpoint.endswith("/dispatches"):
            self.posts.append((endpoint, args))
            if self.timeout:
                raise TimeoutError
            rid = len(self.posts)
            self.add_run(rid, event="workflow_dispatch")
            return {"workflow_run_id": rid}
        if "/jobs?" in endpoint:
            rid = int(endpoint.split("/runs/")[1].split("/")[0])
            return dict(jobs=self.jobs[rid], total_count=len(self.jobs[rid]))
        if "/workflows/" in endpoint:
            self.assertIn("branch=main&created=%3E%3D", endpoint)
            return dict(workflow_runs=list(self.runs.values()), total_count=len(self.runs))
        return self.runs[int(endpoint.rsplit("/", 1)[1])]

    def check(self, minute, workflow=wd.HEAT, clock=None):
        return wd.check(workflow, utc(f"2026-11-30T15:{minute:02}"), self.directory, clock)

    def test_late_native_before_dispatch_then_success(self):
        self.assertIn("grace", self.check(1))
        self.add_run(99)
        self.assertEqual(self.check(3), "active")
        self.add_run(99, "success")
        self.assertEqual(self.check(4), "success")
        self.assertEqual(self.posts, [])

    def test_failed_fallback_backoff_retry_and_success(self):
        self.check(3)
        self.assertEqual(self.posts[0][1], ("--method", "POST", "-f", "ref=main",
                                             "-F", "inputs[observe_only]=true"))
        self.add_run(1, "failure", "workflow_dispatch")
        self.assertEqual(self.check(4), "backoff")
        self.check(5)
        self.assertEqual(self.check(6), "active")
        self.add_run(2, "success", "workflow_dispatch")
        self.assertEqual(self.check(7), "success")
        self.assertEqual(len(self.posts), 2)

    def test_late_native_after_dispatch_blocks_retry(self):
        self.check(3)
        self.add_run(1, "failure", "workflow_dispatch")
        self.add_run(99)
        self.assertEqual(self.check(5), "active")
        self.add_run(99, "success")
        self.assertEqual(self.check(6), "success")
        self.assertEqual(len(self.posts), 1)

    def test_exhaustion_remains_visible_and_late_success_reconciles(self):
        self.check(3)
        self.add_run(1, "cancelled", "workflow_dispatch")
        self.check(5)
        self.add_run(2, "failure", "workflow_dispatch")
        with self.assertRaisesRegex(ValueError, "exhausted"):
            self.check(7)
        self.add_run(99, "success")
        self.assertEqual(self.check(8), "success")
        self.assertEqual(len(self.posts), 2)

    def test_timeout_and_restart(self):
        self.timeout = True
        with self.assertRaises(TimeoutError):
            self.check(3)
        with self.assertRaisesRegex(ValueError, "unknown"):
            self.check(5)
        self.add_run(1, "success", "workflow_dispatch")
        self.assertEqual(self.check(6), "success")
        self.assertEqual(len(self.posts), 1)

    def test_v1_marker_does_not_prove_success(self):
        (self.directory / wd.HEAT).write_text("2026-11-30T15:00:00Z")
        with self.assertRaisesRegex(ValueError, "unknown"):
            self.check(3)
        self.assertEqual(self.posts, [])

    def test_existing_process_holds_lock(self):
        with (self.directory / (wd.HEAT + ".lock")).open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(self.check(3), "busy")
        self.assertEqual(self.posts, [])

    def test_previous_pending_run_blocks_overlap(self):
        self.check(3)
        self.assertEqual(self.check(13), "previous run active")
        self.assertEqual(len(self.posts), 1)

    def test_clock_crosses_slot_while_polling(self):
        self.assertEqual(self.check(9, clock=lambda: utc("2026-11-30T15:10")), "window expired")
        self.assertEqual(self.posts, [])

    def test_skipped_market_job_is_not_success(self):
        self.add_run(99, "success", "workflow_run", [dict(name="quotes", conclusion="skipped")])
        self.assertIn("requested", self.check(11, wd.MARKET))
        self.add_run(1, "success", "workflow_dispatch", [dict(name="quotes", conclusion="success")])
        self.assertEqual(self.check(13, wd.MARKET), "success")

    def test_outside_session_noop_is_not_a_reading(self):
        self.add_run(99, "success", jobs=[dict(name="observation", conclusion="success",
                      steps=[dict(name="Verified intraday reading", conclusion="skipped")])])
        self.assertIn("requested", self.check(3))

    def test_partial_api_data_never_dispatches(self):
        with patch.object(wd, "api", return_value={"workflow_runs": [], "total_count": 1}):
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                self.check(3)
        self.assertEqual(self.posts, [])
