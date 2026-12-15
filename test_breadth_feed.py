import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from breadth_feed import read_adjusted, build_breadth, exchange_window

def utc(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)

def inputs():
    now=utc('2026-12-15T00:00:00')
    days,due=exchange_window(now)
    dates=days+[due.astimezone(timezone.utc).date().isoformat()]
    def chart(symbol, values):
        return {'meta': {'symbol':symbol,'currency':'USD','dataGranularity':'1d'},
                'timestamp':[int(utc(d+'T14:30').timestamp()) for d in dates],
                'indicators':{'quote':[{'close':[12345] * len(dates)}],
                              'adjclose':[{'adjclose':values}]}}
    return now,days,due,{'SPY':chart('SPY',[100]*64+[999]),
                         'RSP':chart('RSP',list(range(100,164))+[999])}

class BreadthTest(unittest.TestCase):
    def test_regular_close_and_half_day_not_before_buffer(self):
        for before, after, prev, close in [
            ('2026-12-14T21:19','2026-12-14T21:20','2026-12-11','2026-12-14'),
            ('2026-12-24T18:19','2026-12-24T18:20','2026-12-23','2026-12-24')]:
            self.assertEqual(exchange_window(utc(before))[0][-1],prev)
            self.assertEqual(exchange_window(utc(after))[0][-1],close)
        self.assertEqual(exchange_window(utc('2026-12-26T14:00'))[0][-1],'2026-12-24')

    def test_uses_same_completed_adjusted_closes_and_exact_windows(self):
        now,days,due,samples=inputs()
        with patch('breadth_feed.fetch_pair',return_value=samples):
            p=build_breadth(now)
        self.assertEqual(p['status'],'ok')
        self.assertEqual(p['as_of'],days[-1])
        self.assertEqual(p['expected_as_of'],days[-1])
        self.assertEqual(p['fresh_until'],int(due.timestamp()))
        self.assertEqual(p['chart'][0],[days[0],100.0])
        self.assertEqual(p['chart'][-1],[days[-1],163.0])
        self.assertAlmostEqual(p['ratio']['20'],100*(163/143-1))
        self.assertAlmostEqual(p['ratio']['63'],63)
        self.assertAlmostEqual(p['rsp20'],p['ratio']['20'])
        self.assertEqual(p['spy20'],0)

    def test_missing_one_session_or_non_adjusted_feed_fails_closed(self):
        now,days,due,samples=inputs()
        samples['RSP']['indicators']['adjclose'][0]['adjclose'][40]=None
        with patch('breadth_feed.fetch_pair',return_value=samples):
            self.assertEqual(build_breadth(now)['status'],'unavailable')
        self.assertEqual(read_adjusted('SPY',samples['RSP']),{})

    def test_failure_retains_only_dated_prior_observation(self):
        now,days,due,samples=inputs()
        with patch('breadth_feed.fetch_pair',return_value=samples):
            before=build_breadth(now)
        with patch('breadth_feed.fetch_pair',side_effect=OSError):
            p=build_breadth(now+timedelta(days=1),before)
        self.assertEqual(p['status'],'stale')
        self.assertEqual(p['as_of'],before['as_of'])
        self.assertNotEqual(p['expected_as_of'],p['as_of'])
        self.assertEqual(p['ratio'],before['ratio'])

if __name__=='__main__': unittest.main()
