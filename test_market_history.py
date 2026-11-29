import io
import json
import unittest
from unittest.mock import patch

from session_feed import fetch_quote

from snapshot import market_history


def build(rows):
    return {'record': {'_evidence': {'macro': {'pulse': {
        'moves': [dict(symbol=symbol, date=day, close=close, change_pct=change)
                  for symbol, day, close, change in rows],
        'components': {'sample': len(rows)},
    }}}}}


class MarketHistoryTests(unittest.TestCase):
    def test_regression_and_same_day_revision_in_one_build(self):
        older = build([('DAX', '2026-11-25', 24702, -1.26),
                       ('SPX', '2026-11-25', 7181, -0.3),
                       ('removed', '2026-11-25', 10, 0)])
        newer = build([('SPX', '2026-11-25', 7182, -0.25),
                       ('DAX', '2026-11-24', 25018, 1.27)])
        market = market_history({'new': newer, 'old': older})
        self.assertEqual([(r['symbol'], r['date'], r['close'], r['change_pct'])
                          for r in market['moves']],
                         [('SPX', '2026-11-25', 7182, -0.25),
                          ('DAX', '2026-11-25', 24702, -1.26)])
        self.assertEqual(market['history']['DAX'][-1], ('2026-11-25', 24702))

class QuoteCurrencyTests(unittest.TestCase):
    def test_quote_currency_is_scoped_to_the_index_and_preserves_the_observation(self):
        cases = [
            ('^STOXX50E', {}, 'EUR', True),
            ('^STOXX50E', {'currency': None}, 'EUR', True),
            ('^STOXX50E', {'currency': ' '}, 'EUR', True),
            ('^STOXX50E', {'currency': 'EUR'}, 'EUR', False),
            ('AAPL', {'currency': 'USD'}, 'USD', False),
            ('AAPL', {}, None, False),
        ]
        for symbol, metadata, expected, uses_fallback in cases:
            with self.subTest(symbol=symbol, metadata=metadata):
                meta = dict(symbol=symbol, regularMarketPrice=6089.2, regularMarketTime=200,
                            currentTradingPeriod={'regular': {'start': 100, 'end': 210}}, **metadata)
                chart = {'meta': meta, 'timestamp': [200], 'indicators': {'quote': [{'close': [6089.2]}]}}
                body = json.dumps({'chart': {'result': [chart]}}).encode()
                with patch('session_feed.urlopen', return_value=io.BytesIO(body)):
                    quote = fetch_quote(symbol)
                self.assertEqual(quote['currency'], expected)
                self.assertEqual(quote.get('currencySource'), 'index_specification' if uses_fallback else None)
                self.assertEqual((quote['price'], quote['at'], quote['path']), (6089.2, 200, [[200, 6089.2]]))
