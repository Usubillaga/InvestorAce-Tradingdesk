# Independent intraday watchdog

## Installation after approval

1. Use one always-on Linux host outside GitHub Actions with cron, a synchronized clock, Python 3.12 with venv, gh on PATH, time-zone data, outbound HTTPS to api.github.com, and a persistent local filesystem supporting flock, fsync and atomic rename. Run as a dedicated unprivileged user. Retain the same state directory across upgrades and restarts. Stop the previous timer before switching versions.
2. Install the reviewed revision at /opt/InvestorAce-Tradingdesk. The matching heat workflow must already be on main: the new success check uses its named verification step. Changes to the heat workflow file itself match its existing push trigger. Plan the rollout accordingly.
3. Create the host environment and run the offline suite from the checkout:

       python3.12 -m venv .watchdog-venv
       .watchdog-venv/bin/pip install exchange-calendars==4.11.3 pandas==2.3.3
       .watchdog-venv/bin/python -m unittest discover -v -s ops

4. Grant a repository-scoped GitHub App installation token or fine-grained token Actions read/write for InvestorAce-Tradingdesk only. Actions must be enabled, with runners available, and both workflows dispatchable on main. The host needs no Contents write permission. Supply GH_TOKEN from the host secret store or authenticate gh as the service user; arrange renewal before expiry. Validate read access as this user using the following command. The first dispatch after activation is the first end-to-end write-permission check.

       gh api repos/Usubillaga/InvestorAce-Tradingdesk/actions/workflows/heat-leaders.yml --jq .state

5. Create the private state directory as the service user and install this entry in that user's crontab only when activation is approved. Adjust paths to match the host; ensure cron can locate gh. Route stdout/stderr and cron failures to an observed host log or mailbox.

       */2 * * * * umask 077 && export STATE_DIRECTORY="$HOME/.local/state/tradingdesk" && mkdir -p "$STATE_DIRECTORY" && /opt/InvestorAce-Tradingdesk/.watchdog-venv/bin/python /opt/InvestorAce-Tradingdesk/ops/scan_watchdog.py

Cron supplies the independent trigger. GitHub API and runner outages can still prevent recovery. No ChatGPT schedule or token is involved. To suspend dispatch, disable the crontab entry and retain the state files.

## Slot and success rules

* Heat follows XNYS regular sessions and the native ten-minute cadence. Market uses the existing UTC :07/:37 cron grid intersected with an open Xetra or NYSE regular session. Both the slot start and the decision must fall in the same open session. This excludes pre/post-market fallback publication. Thanksgiving can still have European quotes. US early closes stop US-only recovery at the actual close. Keep the calendar package current for exceptional closures.
* Each new slot has three minutes of native-start grace. At most two POSTs are reserved per workflow/slot, at least two minutes apart. Recheck active and completed runs each tick. A terminal failed fallback can trigger the second POST only within the same eligible slot. No backlog replay.
* REST API version 2026-03-10 returns workflow_run_id on dispatch. A returned ID is a pending request. Completion requires a green run and either a green quotes job or a successful Verified intraday reading step in the observation job. A skipped job or an out-of-session observation supplies no evidence. Market success certifies execution of the quotes job; instrument-level freshness is a separate property. The timestamp used to associate native runs is GitHub's creation time, not the intended cron time.
* Native intraday heat runs gain a separate read-only observation job on the existing schedule, including its out-of-session ticks. This uses additional Actions runner time. Its failure is visible on the workflow; the existing journal jobs have no dependency on it. Heat fallback passes only observe_only=true. Market fallback invokes the existing market publication workflow, including its normal persist/deploy behavior.
* The host reserves each attempt durably before posting. The same lock covers competing ticks on this host. A queued or in-progress run suppresses dispatch. A known pending fallback from the previous slot is polled to completion before another one is sent. An ambiguous timeout or legacy plain-text marker blocks further POSTs in that slot. A visible successful scan can still resolve it. A native run created after the last API read can overlap an accepted fallback; GitHub does not offer a conditional dispatch tied to the scheduler. No running workflow is cancelled.
* Check cron stderr for unknown, exhausted, incomplete-list, credentials or calendar errors. Compare slot, run_id and attempt count in the per-workflow JSON file with Actions and job details. A stuck known run continues to block fallback until it becomes terminal. An ambiguous untracked request is suppressed for its slot only. Retain state when investigating; deleting the file can create a duplicate.

Reference: https://docs.github.com/en/rest/actions/workflows?apiVersion=2026-03-10#create-a-workflow-dispatch-event
