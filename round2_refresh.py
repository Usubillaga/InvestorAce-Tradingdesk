"""Refresh dist/paper-round2.json from the published InvestorAce report, only if it reconciles.

The desk bundles the round-two journal as its offline copy and journal_audit.py checks that copy. It was written
once on 25 Nov 2026 and never refreshed, so the audit found the valuation stuck at 24 Nov (27 Nov 2026). This
step takes the report InvestorAce publishes every build, and keeps the bundled file when the new one is missing,
older, from another round, or does not reconcile its opening balances and closing valuation.
"""
import json
import math
import sys
from pathlib import Path
from urllib.request import Request, urlopen

SOURCE = 'https://usubillaga.github.io/InvestorAce/paper-round2.json'
TARGET = Path('dist/paper-round2.json')


def problems(new, old):
    out = []
    for key in ('round', 'entry', 'end'):
        if new.get(key) != old.get(key):
            out.append(f'{key} {new.get(key)!r} != {old.get(key)!r}')
    if set(new.get('accounts', {})) != set(old.get('accounts', {})):
        out.append('different accounts')
    if (new.get('mark') or '') < (old.get('mark') or ''):
        out.append(f"older mark {new.get('mark')} < {old.get('mark')}")
    if (new.get('built') or '') < (old.get('built') or ''):
        out.append('older build')
    rates = {'EUR': 1, 'USD': new.get('fx')}
    def valid(n):
        return type(n) in (float, int) and math.isfinite(n)

    capitals = []
    for name, book in new.get('accounts', {}).items():
        try:
            def value(field):
                return sum(p['shares'] * p[field] * rates[p['currency']] for p in book['positions'])

            opening, closes = value('entry'), value('close')
            capital, invested, cash = book['capital'], book['invested'], book['cash']
            last = book['days'][-1]
            nav, day = last['nav'], last['day']
            if not all(map(valid, (opening, closes, capital, invested, cash, nav))) or capital <= 0:
                out.append(f'{name}: invalid accounting values')
                continue
        except (KeyError, IndexError, TypeError, OverflowError):
            out.append(f'{name}: incomplete account')
            continue
        capitals.append(capital)
        for label, amount, expected in (
            ('opening invested', invested, opening),
            ('opening cash', cash, capital - opening),
            ('closing NAV', nav, cash + closes),
        ):
            if not math.isclose(amount, expected, abs_tol=0.02, rel_tol=0):
                out.append(f'{name}: {label} {amount:.2f} != expected {expected:.2f}')
        if day != new.get('mark'):
            out.append(f'{name}: last valuation {day} != mark {new.get("mark")}')
    if capitals and not math.isclose(min(capitals), max(capitals), abs_tol=0.02, rel_tol=0):
        out.append('different opening capital')
    return out


def main(fetch=None):
    old = json.loads(TARGET.read_text())
    try:
        raw = fetch() if fetch else urlopen(Request(SOURCE, headers={'User-Agent': 'InvestorAce desk'}), timeout=30).read()
        new = json.loads(raw)
    except Exception as exc:                 # keep the bundled copy; the page still loads the live report itself
        print(f'::notice::Round-two report unavailable ({type(exc).__name__}); keeping {old.get("mark")}')
        return False
    found = problems(new, old)
    if found:
        print('::notice::Round-two report not taken: ' + '; '.join(found))
        return False
    TARGET.write_text(json.dumps(new, ensure_ascii=False, indent=1) + '\n')
    print(f'Round-two journal {old.get("mark")} -> {new.get("mark")}')
    return True


if __name__ == '__main__':
    main()
    sys.exit(0)
