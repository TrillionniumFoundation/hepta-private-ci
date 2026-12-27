"""Clock identities, lifecycle and crossover controls, SDK independent."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import gc
from time import perf_counter_ns as now
from unittest import TestCase
from unittest.mock import patch

from ..amortize.study import Reference
from ..consume.local import Approval
from ..lookup.index import oracle
from .clock import Clocked, Cycles, ordering
from .study import CONDITIONS, schedule, tasks


class Crossover(TestCase):
    def test_balanced(self):
        for condition in CONDITIONS:
            for manual in (False, True):
                orders = [z[-1] for b in range(6) for z in schedule(b) if z[:-1] == (*condition, manual)]
                self.assertEqual(sorted(orders), ["MSSM"]*3+["SMMS"]*3)
        for i in range(6):
            self.assertEqual(len(list(schedule(i))), 16)
            for kind in ("common", "separate"):
                self.assertEqual(len(list(tasks(i, kind))), 24)

    def test_receipt_late_applied_early(self):
        rows = [[1, 100, 105, 110, 109], [1, 130, 138, 154, 153], [2, 180, 190, 200, 0]]
        times = ordering(rows, [120, 160, 210], [131, 162, 212], [42, 5, 4])
        self.assertEqual(times[:6], [1, 1, 0, 1, 0, 1])
        self.assertEqual(times[6:12], [8, 8, 16, 0, 1, 1])
        with self.assertRaises(ValueError):
            ordering(rows, [120, 160, 210], [141, 162, 212], [42, 5, 4])

    def test_demand_first(self):
        a = ordering([[1, 1, 2, 3, 0], [1, 11, 0, 9, 0]], [4, 14], [10, 15], [8, 2])
        self.assertEqual(a[:6], [1, 0, 0, 0, 1, 1])

    def test_restore(self):
        previous = list(gc.callbacks)
        with self.assertRaises(ValueError):
            with Cycles(True) as collect:
                self.assertFalse(gc.isenabled())
                raise ValueError("expected")
        self.assertTrue(gc.isenabled())
        self.assertEqual(gc.callbacks, previous)
        self.assertGreater(collect.counts[2], 0)

    def open(self):
        pool = self.enterContext(ThreadPoolExecutor(1))
        source = Reference(807, 912)
        row = oracle(source, next(tasks(0, "common")), approved=True)
        w = Clocked(pool, None, None, source, "Q", "M")
        self.addCleanup(w.release)
        self.addCleanup(w.call, "close")
        t = Approval("old", row.key.site, 1, True, True, now()+10**10)
        return row, w, t

    def send(self, row, w, t):
        w.call("issue", t)
        w.call("propose", t, row.context, None)
        self.assertEqual(w.call("demand", t, row.context, row.key, 1, row.points, now()), row.expected)
        w.finish(terminal=True, approved=True)

    def test_ordered_pair(self):
        row, w, t = self.open()
        self.send(row, w, t)
        self.send(row, w, replace(t, unit="again"))
        w.flush()
        self.assertEqual(w.measure()[:4], [1, 1, 0, 1])
        self.assertEqual(w.measure()[10:12], [1, 1])
        self.assertEqual(w.details()[:5], [2, 2, 1, 0, 1])

    def test_retract_pending(self):
        row, w, t = self.open()
        self.send(row, w, t)
        w.withdraw(t.unit)
        self.send(row, w, replace(t, unit="again"))
        w.flush()
        self.assertEqual(w.details()[:5], [1, 1, 0, 1, 1])
        self.assertEqual(w.site.meter["spec"], 0)

    def test_expiring_memory(self):
        row, w, t = self.open()
        self.send(row, w, t)
        expired = t.until+1
        w.site.clock = lambda: expired
        with patch("host.stream30.envelope.channel.now", return_value=expired):
            self.send(row, w, replace(t, unit="again", until=expired+10**10))
        w.flush()
        self.assertEqual(w.details()[:3], [2, 0, 1])
        self.assertFalse(w.site.policy.live)
