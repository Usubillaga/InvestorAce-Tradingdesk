# InvestorAce Trading Desk

Static dashboard for the InvestorAce Trading Desk trial. It includes a pinned snapshot derived from the public [InvestorAce repository](https://github.com/Usubillaga/InvestorAce). Backtest, Frozen-OOS, paper trading, and live observations have separate views.

The browser stores manually recorded trades and reviews under the dashboard's origin. Exports contain local journal records and Build metadata. The JSON import accepts live records from a Desk export.

## Company research

- 2026-11-26 · [Alantra Partners · ACP settlement, segment results and capital allocation](research/alantra-2026-11-26.md) (ES / EN / DE)

## Run locally

From the repository root, serve the checked-in dashboard over HTTP:

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser.

## Rebuild the archive snapshot

Use a clean clone of Usubillaga/InvestorAce with enough history to include the first commits for the Frozen-OOS definitions. Pin the desired published source revision, then run:

```sh
python -m pip install -r /absolute/path/to/InvestorAce/requirements.txt
python snapshot.py /absolute/path/to/InvestorAce
node --check dist/app.js
```

The generator resolves the current Build using the repository's existing validator and traverses only its published ancestry. Each ancestor is verified for its report hash, observation hash, model-bundle hash and capture date. The current scorecard is projected directly from the verified observation. The Desk replays the Paper ledger using the publication code from the pinned revision and the verified decision Builds. It compares the recorded decisions, account balances, positions and orders against the replay. Individual orders link to their decision Build and to the replay step that first recorded a fill. A malformed or inconsistent journal produces a review case while the independent sections still render. The paired exit experiment is checked separately.

Frozen portfolio weights and dates are checked against their first Git revision. The first available archived closing price for each session is used for evaluation. The regular model Paper report and the retrospective Backtest are presented separately.

The Desk uses a versioned archive snapshot and has no broker connection. Rebuild `dist/snapshot.json` to incorporate another InvestorAce archive revision.

## Market session

The Market session workflow samples Yahoo Finance on a half-hourly weekday schedule covering European and US regular sessions. GitHub may queue or skip scheduled runs. The site polls the latest published sample once per minute and displays exchange timestamps. Intraday breadth counts covered InvestorAce listings with a fresh regular-session price relative to their previous close. Daily amplitude uses the session high minus low divided by the previous close.

The market page also displays observational RSP/SPY relative strength using synchronized USD adjusted closes on the XNYS regular-session schedule. The last 64 completed sessions must be present in both ETFs from the same Yahoo endpoint. The 1-, 20-, and 63-session readings show changes in the adjusted ratio (not percentage-point differences). Dates are eligible 20 minutes after scheduled close, including shortened sessions. If an update fails, the last published value is dated and marked stale once a newer session is due. There is no intraday fallback, buy gate, alert, or paper-account input for this series.

The Market view also reads the shared InvestorAce credit-regime panel from the same GitHub Pages origin. It uses the Office of Financial Research's published **global Credit contribution** for context, not a U.S. high-yield spread. The optional ICE comparison stays in browser memory and is neither sent nor included in Desk exports. If the sibling deployment or its data is unavailable, the panel does not signal a regime. Neither series changes scores, the panic rule, or paper trades.

The Market view also shows the **Makro-Stressalarm**, separate from the OFR panel. The [InvestorAce GitHub Action](https://github.com/Usubillaga/InvestorAce/actions/workflows/macro-pressure.yml) updates one shared snapshot on weekdays. Both dashboards read the same dated state; Tradingdesk does not run a second calculation. The feed publishes the combined state and transition date, not licensed ICE observations or changes. An unavailable or expired snapshot cannot appear as a current signal. This alert is observational and does not change any strategy or account.

While the Desk is open, its browser-local intraday paper accounts mirror pending orders from the verified daily model. Each starts with EUR 10,000. The simulator requires a subsequent fresh regular-session quote, a valid decision signal, and fresh EUR/USD for USD orders. Simulations use fractional shares, the model order budget and a 0.10% fee. Execution at the observed indicative price omits spread, order-book depth and slippage. The dated daily-close accounts remain the reference experiment. The public feed contains instrument quotes. Browser cash balances, holdings and fills are stored locally. Suspended and closed tabs miss executions.
