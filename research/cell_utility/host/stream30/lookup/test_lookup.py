"""Independent formula, bounded service and wire accounting. No Agents SDK needed."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from time import perf_counter_ns as now
from unittest import TestCase
from unittest.mock import patch

from ..consume.local import Approval, Key
from ..consume.study import cases
from .index import Grants, Kernel, Source, oracle
from .service import Search
from .wire import Link, Receiver


class Reference(TestCase):
    def test_equivalent_all_methods(self):
        s = Source(1007)
        kernel = Kernel(s.n)
        for i in range(6):
            for v in (1, 2):
                for j in range(6):
                    x, target = s.slabs[i, v], s.probes[i, v][j]
                    hist = kernel.compute(x, target, None)
                    for bound in (0, 431, 755, 2040):
                        direct = kernel.compute(x, target, bound)
                        self.assertEqual(direct, int(hist.data[bound]))
                    self.assertEqual(direct, s.n)
                    self.assertFalse(x.flags.writeable)
        row = list(cases(1))[0]
        with self.assertRaises(PermissionError):
            oracle(s, row)
        expected = oracle(s, row, approved=True).expected
        self.assertEqual(expected, kernel.compute(s.slabs[0, 1], s.probes[0, 1][row.key.method],
                                                  430+row.expected % 450))


class Rights(TestCase):
    def setUp(self):
        self.source = Source(99)
        self.t = Approval("test", 0, 1, True, True, 80)
        self.r = Grants(demand=True)
        self.s = Search("F", 1, self.source, self.r, clock=lambda: 1)
        self.s.issue(self.t)

    def test_no_preview_without_permission(self):
        with patch.object(self.source, "read", side_effect=AssertionError("pre-read")):
            self.s.propose(self.t, 1)
            with self.assertRaises(PermissionError):
                Search("U", 1, self.source, self.r)
            self.assertNotIn("reads", self.s.meter)
            self.r.demand = False
            with self.assertRaises(PermissionError):
                self.s.demand(self.t, 0, Key(0, 1, 0), 1, [1]*4, 0)
        self.assertFalse(self.s.cache)

    def test_no_profile_permit_or_wrong_scope(self):
        t = replace(self.t, observe=False)
        s = Search("F", 1, self.source, Grants(demand=True, preview=True), clock=lambda: 1)
        s.issue(t)
        with patch.object(self.source, "read", side_effect=AssertionError("no consent")):
            with self.assertRaises(ValueError):
                s.propose(t, 4)
            with self.assertRaises(ValueError):
                s.demand(t, 0, Key(1, 1, 0), 1, [1]*4, 0)

    def test_revoke_while_building(self):
        self.r.preview = True
        original = self.s.kernel.compute

        def delayed(*args):
            obj = original(*args)
            self.r.preview = False
            return obj

        with patch.object(self.s.kernel, "compute", side_effect=delayed):
            self.s.propose(self.t, 0)
        self.assertFalse(self.s.cache)
        self.assertEqual(self.s.meter["rejected"], 1)
        self.s.demand(self.t, 0, Key(0, 1, 0), 1, [2]*4, now())
        self.assertEqual(self.s.meter["direct"], 1)

    def test_cached_result_still_needs_read_grant(self):
        self.r.preview = True
        self.s.propose(self.t, 1)
        a = (self.t, 1, Key(0, 1, 1), 1, [4]*5, now())
        self.s.demand(*a)
        self.r.demand = False
        with self.assertRaises(PermissionError):
            self.s.demand(*a)
        self.assertEqual(self.s.meter["reads"], 1)

    def test_next_edition(self):
        self.r.preview = True
        self.s.propose(self.t, 1)
        self.s.epoch(2)
        self.assertFalse(self.s.cache)
        with self.assertRaises(PermissionError):
            self.s.propose(self.t, 1)
        self.assertEqual(self.s.meter["obsolete"], 1)
        self.assertEqual(self.s.meter["unused"], 1)

    def test_wire_and_unrelated_demand(self):
        with ThreadPoolExecutor(1) as pool:
            link = Link(pool, Receiver(None, None, self.source))
            link.call("open", "F", 1, dict(demand=True, preview=True))
            t = replace(self.t, until=now()+10**9)
            link.call("issue", t)
            link.call("propose", t, 1)
            a = (t, 1, Key(0, 1, 0), 1, [1]*4, now())
            answer = link.call("demand", *a)
            self.assertEqual(link.call("demand", *a), answer)
            link.call("revoke")
            with self.assertRaises(PermissionError):
                link.call("demand", *a)
            result = link.call("close")
            self.assertEqual(result["wrong"], 1)
            self.assertEqual(result["accepted"], 1)
            self.assertEqual(result["reads"], 2)
            self.assertEqual(result["replayed"], 1)
            pay = link.accounting()
            self.assertEqual(pay["demand"][0], 3)
            self.assertEqual(sum(row[0] for row in pay.values()), 8)
            self.assertTrue(all(min(row) > 0 for row in pay.values()))
