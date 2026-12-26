import unittest
from ..direct_flight_closed.test_formula import updates
from .ledger import Activity, ledger, guard, analyze, publication, envelope, TIMES, STAGES
from .study import scenario


class Liquidity(unittest.TestCase):
    def test_cash_dates(self):
        batch = {8: Activity(26, 1, 10, 1)}
        prices = {3: 42, 51: 42}
        targets = [1078,9078,9120,9162]
        for when, expected in zip(TIMES, targets, strict=True):
            lines = ledger(batch, prices, 42, 8000, when)
            report = analyze(lines, 10000-1036-84-42-8000, 8000)
            self.assertEqual(report[2], expected)
            self.assertTrue(report[4] > 0)
            self.assertEqual(guard(iter(lines), 0)[0], STAGES.index("price"))

    def test_deferred_last(self):
        actions = {575: Activity(0,1,0,1)}
        for when, target in zip(TIMES, (1000,9000,9040,9040), strict=True):
            lines = ledger(actions, {}, 40, 8000, when)
            self.assertEqual(analyze(lines, 960, 8000)[2], target)

    def test_stop(self):
        def no_future():
            yield 0, "tool", -1000
            raise AssertionError("future credit must not be read")
        self.assertEqual(guard(no_future(), 999), (2, 999))
        self.assertEqual(guard([(0,"tool",-1000)], 1000), (0,0))

    def test_failed_check(self):
        out = scenario({13: Activity(26, 1, 10, 0)}, {3:42}, {"absolute":44,"context":42})
        self.assertTrue(all(r[2] == r[3] == -r[4] for r in out["readings"]))
        self.assertEqual(out["readings"][-1][3], 1120)
        self.assertEqual(envelope(8000), 4796461)

    def test_overlap(self):
        frames = {1: updates(3,i1=1,i2=2), 2: updates(3,i0=2), 13: updates(1,i0=5)}
        for reverse in (False,True):
            self.assertEqual(publication(frames, reverse), {3:17*8, 51:42})
