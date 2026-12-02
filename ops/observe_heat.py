"""Read the verified upstream observation without running either paper journal."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path



def observation(now, calendar, timezone_ny, monitor):
    day = now.astimezone(timezone_ny).date().isoformat()
    if not calendar.is_session(day) or not calendar.session_open(day) <= now < calendar.session_close(day):
        return None
    # Two ten-minute scan intervals allow for the upstream publication delay.
    sample = monitor(day, intraday_at=now, since=now - timedelta(minutes=20))
    if sample is None:
        raise ValueError("No verified intraday observation from the last 20 minutes.")
    return json.dumps(sample, ensure_ascii=False, allow_nan=False)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from heat_leaders import CAL, NY, monitor

    try:
        message = observation(datetime.now(timezone.utc), CAL, NY, monitor)
        if message is not None and "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a") as output:
                print("observed=true", file=output)
        if message is None:
            message = "Outside the regular US session."
        status = 0
    except (ValueError, OSError, KeyError) as exc:
        message = f"Intraday observation unavailable: {exc}"
        status = 1
    print(message)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            print(message, file=summary)
    sys.exit(status)
