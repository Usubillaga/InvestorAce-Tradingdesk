"""Recover current intraday slots from one independent Linux timer."""
import fcntl
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from functools import cache
from pathlib import Path

import exchange_calendars as xcals

REPO = "Usubillaga/InvestorAce-Tradingdesk"
API = f"repos/{REPO}/actions"
MARKET = "market.yml"
HEAT = "heat-leaders.yml"
GRACE = timedelta(minutes=3)
BACKOFF = timedelta(minutes=2)
MAX_REQUESTS = 2


@cache
def calendar(name):
    return xcals.get_calendar(name)


def due_slot(workflow, now):
    now = now.astimezone(timezone.utc)
    width = 30 if workflow == MARKET else 10
    offset = 7 if workflow == MARKET else 0
    shifted = now - timedelta(minutes=offset)
    slot = shifted.replace(minute=shifted.minute // width * width, second=0, microsecond=0)
    slot += timedelta(minutes=offset)
    if now - slot < GRACE:
        return None
    if workflow == MARKET and not 7 <= slot.hour <= 21:
        return None
    for name in (("XETR", "XNYS") if workflow == MARKET else ("XNYS",)):
        cal = calendar(name)
        day = slot.date().isoformat()
        if cal.is_session(day) and cal.session_open(day) <= slot <= now < cal.session_close(day):
            return slot
    return None


def api(endpoint, *args):
    raw = subprocess.check_output(
        ["gh", "api", "-H", "X-GitHub-Api-Version: 2026-03-10", endpoint, *args],
        text=True, timeout=30)
    return json.loads(raw)


def scan_status(workflow, run):
    if run["status"] != "completed":
        return "active"
    if run["conclusion"] != "success":
        return "failed"
    jobs = api(f"{API}/runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100")
    if len(jobs["jobs"]) != jobs["total_count"]:
        raise ValueError("Incomplete job list")
    for job in jobs["jobs"]:
        if job["conclusion"] != "success":
            continue
        if workflow == MARKET and job["name"] == "quotes":
            return "success"
        if workflow == HEAT and job["name"] == "observation" and any(
            step["name"] == "Verified intraday reading" and step["conclusion"] == "success"
            for step in job["steps"]
        ):
            return "success"
    return "failed"


def save(path, state):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w") as out:
        json.dump(state, out)
        out.flush()
        os.fsync(out.fileno())
    tmp.replace(path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def check(workflow, now, directory, clock=None):
    # A stable lock inode covers lookup, reservation, dispatch and acknowledgement.
    with (directory / (workflow + ".lock")).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "busy"
        return reconcile(workflow, now, directory / workflow, clock)


def reconcile(workflow, now, path, clock):
    slot = due_slot(workflow, now)
    stamp = slot.strftime("%Y-%m-%dT%H:%M:%SZ") if slot else None
    state = {}
    if path.exists():
        raw = path.read_text().strip()
        if raw.endswith("Z") and not raw.startswith("{"):
            # A v1 marker proves only that a request may already exist.
            datetime.strptime(raw, "%Y-%m-%dT%H:%M:%SZ")
            state = dict(slot=raw, attempts=1, phase="unknown")
        else:
            state = json.loads(raw)
            if state["phase"] not in {"unknown", "requested", "failed", "success"}:
                raise ValueError("Invalid watchdog state")

    # Finish tracking a known fallback even across slot and session boundaries.
    if state.get("phase") == "requested":
        result = scan_status(workflow, api(f"{API}/runs/{state['run_id']}"))
        if result == "active" and state["slot"] != stamp:
            return "previous run active"
        if result != "active":
            state["phase"] = result
            save(path, state)
            print(f"{workflow} {state['slot']} run {state['run_id']} {result}", flush=True)

    if not slot:
        return "outside window or grace"
    if state.get("slot") != stamp:
        state = dict(slot=stamp, attempts=0, phase="failed")
    if state["phase"] == "success":
        return "success"

    listing = api(f"{API}/workflows/{workflow}/runs?branch=main&created=%3E%3D{stamp}&per_page=100")
    if len(listing["workflow_runs"]) != listing["total_count"]:
        raise ValueError("Incomplete workflow run list")
    active = state["phase"] == "requested"
    for run in listing["workflow_runs"]:
        if run["event"] not in {"schedule", "push", "workflow_dispatch", "workflow_run"}:
            continue
        result = scan_status(workflow, run)
        if result == "success":
            # A late native success covers the slot. Keep tracking any active fallback.
            if state["phase"] != "requested":
                state.update(phase="success", run_id=run["id"])
                save(path, state)
            return "success"
        active |= result == "active"
    if active:
        return "active"
    if state["phase"] == "unknown":
        raise ValueError(f"{stamp}: dispatch outcome unknown; holding this slot")
    if state["attempts"] >= MAX_REQUESTS:
        raise ValueError(f"{stamp}: exhausted {MAX_REQUESTS} dispatch attempts")
    current = clock() if clock else now
    if due_slot(workflow, current) != slot:
        return "window expired"
    if state["attempts"] and current.timestamp() - state["last"] < BACKOFF.total_seconds():
        return "backoff"

    state.update(phase="unknown", attempts=state["attempts"] + 1, last=current.timestamp())
    save(path, state)
    fields = ["-f", "ref=main"]
    if workflow == HEAT:
        fields.extend(["-F", "inputs[observe_only]=true"])
    response = api(f"{API}/workflows/{workflow}/dispatches", "--method", "POST", *fields)
    run_id = response["workflow_run_id"]
    if type(run_id) is not int or run_id < 1:
        raise ValueError("Missing dispatch run ID")
    state.update(phase="requested", run_id=run_id)
    save(path, state)
    return f"requested {run_id} (attempt {state['attempts']})"


if __name__ == "__main__":
    def utc_now():
        return datetime.now(timezone.utc)

    directory = Path(os.environ["STATE_DIRECTORY"])
    directory.mkdir(parents=True, exist_ok=True)
    errors = []
    for workflow in (MARKET, HEAT):
        try:
            print(workflow, check(workflow, utc_now(), directory, utc_now), flush=True)
        except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
            errors.append(f"{workflow}: {exc}")
    if errors:
        sys.exit("\n".join(errors))
