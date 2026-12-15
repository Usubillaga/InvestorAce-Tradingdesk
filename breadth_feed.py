"""Observational RSP/SPY total-return proxy for the Tradingdesk market page."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from math import isfinite
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

SYMBOLS = ('SPY', 'RSP')
SCHEMA = 'rsp-spy-breadth-v1'
NEW_YORK = ZoneInfo('America/New_York')
PUBLICATION_LAG = timedelta(minutes=20)
WINDOW = 64


def exchange_window(now):
    import exchange_calendars as xcals

    cal = xcals.get_calendar('XNYS')
    today = now.astimezone(NEW_YORK).date()
    days = cal.sessions_in_range((today-timedelta(days=140)).isoformat(),
                                 (today+timedelta(days=14)).isoformat())
    ready = [d for d in days if cal.session_close(d) + PUBLICATION_LAG <= now]
    first_pending = days[len(ready)]
    return ([d.date().isoformat() for d in ready[-WINDOW:]],
            (cal.session_close(first_pending) + PUBLICATION_LAG).to_pydatetime())


def read_adjusted(symbol, result):
    meta = result['meta']
    if (meta.get('symbol'), meta.get('currency'), meta.get('dataGranularity')) != (symbol, 'USD', '1d'):
        return {}
    times = result['timestamp']
    marks = result['indicators']['adjclose'][0]['adjclose']
    if len(times) != len(marks):
        return {}
    days = {}
    for epoch, mark in zip(times, marks):
        date = datetime.fromtimestamp(epoch, NEW_YORK).date().isoformat()
        if date in days:
            return {}
        days[date] = (mark if type(mark) in (int, float) and isfinite(mark) and mark > 0 else None)
    return days


def fetch_pair(host):
    def fetch(symbol):
        url = f'https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}?range=6mo&interval=1d&includeAdjustedClose=true'
        with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=5) as response:
            return json.load(response)['chart']['result'][0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(zip(SYMBOLS, pool.map(fetch, SYMBOLS)))


def build_breadth(now=None, previous=None):
    """Require both adjusted closes on the same 64 expected exchange sessions."""
    now = now or datetime.now(timezone.utc)
    prior = previous if isinstance(previous, dict) and previous.get('schema') == SCHEMA and previous.get('as_of') else {}
    meta = dict(schema=SCHEMA, checked_at=int(now.timestamp()), source='Yahoo Finance')
    try:
        days, next_close = exchange_window(now)
        meta.update(expected_as_of=days[-1], fresh_until=int(next_close.timestamp()))
        if prior.get('as_of') == days[-1] and prior.get('status') == 'ok':
            return prior
        for host in ('query1', 'query2'):
            try:
                pair = fetch_pair(host)
                histories = {s: read_adjusted(s, pair[s]) for s in SYMBOLS}
                closes = {s: [histories[s].get(d) for d in days] for s in SYMBOLS}
                if len(days) != WINDOW or not all(all(lst) for lst in closes.values()):
                    continue
                spy, rsp = (closes[s] for s in SYMBOLS)
                rel = [r/s for r, s in zip(rsp, spy)]
                def pct(values, n):
                    return round(100 * (values[-1]/values[-n-1]-1), 8)
                return dict(meta, status='ok', as_of=days[-1],
                            ratio={str(n): pct(rel, n) for n in (1, 20, 63)},
                            spy20=pct(spy, 20), rsp20=pct(rsp, 20),
                            chart=[[d, round(100*r/rel[0], 5)] for d, r in zip(days, rel)])
            except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError):
                continue
    except (ImportError, ValueError, IndexError, OverflowError) as error:
        print(f'::warning::Breadth calendar unavailable: {type(error).__name__}')
    if prior and (not meta.get('expected_as_of') or prior['as_of'] <= meta['expected_as_of']):
        return dict(prior, **meta, status='stale')
    return dict(meta, status='unavailable')
