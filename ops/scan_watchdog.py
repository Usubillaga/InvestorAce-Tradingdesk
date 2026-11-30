"""Run on one independent UTC timer. Recover missing intraday scan starts."""
import json
import os
from zoneinfo import ZoneInfo
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = "Usubillaga/InvestorAce-Tradingdesk"


def due_slot(workflow, now):
    # Allow three minutes for a native start before dispatching a fallback.
    cutoff = now - timedelta(minutes=3)
    if cutoff.weekday() >= 5 or cutoff.date() != now.date():
        return None
    if workflow == "heat-leaders.yml":
        if not 13 <= now.hour <= 20 or cutoff.hour < 13:
            return None
        slot = cutoff.replace(minute=cutoff.minute // 10 * 10, second=0, microsecond=0)
        # Avoid dispatching the observer during the premarket or after regular hours.
        local = slot.astimezone(ZoneInfo("America/New_York"))
        local_now = now.astimezone(local.tzinfo)
        if (local.hour, local.minute) < (9, 30) or local_now.hour >= 16:
            return None
        return slot
    start = cutoff.replace(hour=7, minute=7, second=0, microsecond=0)
    elapsed = (cutoff - start) // timedelta(minutes=30)
    if not 0 <= elapsed < 30 or now.hour > 21:
        return None
    return start + elapsed * timedelta(minutes=30)


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True, timeout=30)


def check(workflow, now, state_dir):
    slot = due_slot(workflow, now)
    if slot is None:
        return
    stamp = slot.strftime("%Y-%m-%dT%H:%M:%SZ")
    marker = state_dir / workflow
    if marker.exists() and marker.read_text() == stamp:
        return
    url = (f"repos/{REPO}/actions/workflows/{workflow}/runs?branch=main"
           f"&created=%3E%3D{stamp}&per_page=100")
    runs = json.loads(gh("api", url))["workflow_runs"]
    # A workflow_run can finish green with its quotes job skipped.
    for run in runs:
        if workflow == "market.yml" and run["event"] == "workflow_run" and run["conclusion"] == "success":
            jobs_url = f"repos/{REPO}/actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs"
            jobs = json.loads(gh("api", jobs_url))["jobs"]
            if any(job["name"] == "quotes" and job["conclusion"] == "success" for job in jobs):
                return
    if any(r["event"] in {"schedule", "push", "workflow_dispatch"}
           and r["conclusion"] in {None, "success"} for r in runs):
        return
    args = ["workflow", "run", workflow, "--repo", REPO, "--ref", "main"]
    if workflow == "heat-leaders.yml":
        args.extend(["-f", "observe_only=true"])
    gh(*args)
    tmp = marker.with_suffix(".tmp")
    tmp.write_text(stamp)
    tmp.replace(marker)
    print(f"{stamp} fallback requested for {workflow}", flush=True)


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    state_dir = Path(os.environ["STATE_DIRECTORY"])
    state_dir.mkdir(parents=True, exist_ok=True)
    errors = []
    for name in ("market.yml", "heat-leaders.yml"):
        try:
            check(name, now, state_dir)
        except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
            errors.append(f"{name}: {exc}")
    if errors:
        sys.exit("\n".join(errors))
