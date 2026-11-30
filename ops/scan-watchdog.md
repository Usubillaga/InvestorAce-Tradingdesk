# Independent scan timer

Run this timer on one always-on Linux host outside GitHub Actions with Python 3.9+, gh, and flock. The service account needs repository Actions read/write to list runs and dispatch the existing workflows on main. Use a dedicated account with access only to this repository. Supply GH_TOKEN through the host's secret store or authenticate gh as that service account. Merge the observe_only input before enabling the timer.

Example crontab (replace the absolute checkout path). The script evaluates schedules in UTC regardless of host time zone.

```cron
*/2 * * * * umask 077 && mkdir -p "$HOME/.local/state/tradingdesk" && STATE_DIRECTORY="$HOME/.local/state/tradingdesk" flock -n "$HOME/.local/state/tradingdesk/lock" python3 /opt/InvestorAce-Tradingdesk/ops/scan_watchdog.py
```

After three minutes of grace the timer requests a missing scan for the most recent eligible slot. It does not backfill earlier slots. Native runs may still start late. Market recovery uses the normal publication workflow. The heat fallback only records its verified source reading in the Actions job summary, and fails when no fresh reading exists during regular trading. It does not reconstruct missed observations or update paper accounts. Failure to reach GitHub is reported by the host command. Check the host's cron logs and the Actions run list for dispatches.
