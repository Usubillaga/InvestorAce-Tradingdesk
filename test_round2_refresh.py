import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

import round2_refresh as r

BUNDLED = json.loads(Path('dist/paper-round2.json').read_text())


def later(days=1):
    """The bundled report moved `days` sessions on (dates relative to the bundle, which advances every day)."""
    from datetime import date, datetime, timedelta
    new = copy.deepcopy(BUNDLED)
    new['mark'] = str(date.fromisoformat(new['mark']) + timedelta(days=days))
    built = datetime.fromisoformat(new['built']) if new.get('built') else datetime(2026, 11, 27)
    new['built'] = (built + timedelta(days=max(days, 1))).isoformat()
    for book in new['accounts'].values():
        last = dict(book['days'][-1], day=new['mark'])
        book['days'] = book['days'] + [last]
    return new


class Refresh(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.dir.name)
        Path('dist').mkdir()
        Path('dist/paper-round2.json').write_text(json.dumps(BUNDLED))

    def tearDown(self):
        os.chdir(self.cwd)
        self.dir.cleanup()

    def test_takes_a_newer_reconciled_report(self):
        new = later()
        self.assertTrue(r.main(fetch=lambda: json.dumps(new).encode()))
        self.assertEqual(json.loads(Path('dist/paper-round2.json').read_text())['mark'], new['mark'])

    def test_keeps_the_bundle_when_the_report_is_wrong_or_missing(self):
        bad = later()
        bad['accounts']['rules']['days'][-1]['nav'] += 5
        for fetch in (lambda: json.dumps(bad).encode(), lambda: (_ for _ in ()).throw(OSError('offline')),
                      lambda: json.dumps(dict(later(), round='v19')).encode()):
            self.assertFalse(r.main(fetch=fetch))
            self.assertEqual(json.loads(Path('dist/paper-round2.json').read_text())['mark'], BUNDLED['mark'])
        self.assertIn('older mark', '; '.join(r.problems(dict(BUNDLED, mark='2026-11-20'), BUNDLED)))


class AccountingGate(unittest.TestCase):
    def assert_rejected(self, change, reason):
        from unittest.mock import Mock, patch
        new = later()
        change(new['accounts']['rules'])
        with patch.object(r, 'TARGET', Mock()) as target:
            target.read_text.return_value = json.dumps(BUNDLED)
            self.assertIn(reason, '; '.join(r.problems(new, BUNDLED)))
            self.assertFalse(r.main(fetch=lambda: json.dumps(new).encode()))
            target.write_text.assert_not_called()

    def test_rejects_offsetting_cash_and_nav_error(self):
        def corrupt(book):
            book['cash'] += 100
            book['days'][-1]['nav'] += 100
        self.assert_rejected(corrupt, 'opening cash')

    def test_rejects_unequal_opening_capital_even_when_balanced(self):
        def corrupt(book):
            book['capital'] += 100
            book['cash'] += 100
            book['days'][-1]['nav'] += 100
        self.assert_rejected(corrupt, 'different opening capital')

    def test_rejects_incorrect_reported_investment(self):
        def corrupt(book):
            book['invested'] += 100
        self.assert_rejected(corrupt, 'opening invested')

    def test_rejects_nonfinite_capital(self):
        def corrupt(book):
            book['capital'] = float('inf')
        self.assert_rejected(corrupt, 'invalid accounting values')


if __name__ == '__main__':
    unittest.main()
