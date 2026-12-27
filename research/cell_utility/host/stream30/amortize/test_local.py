"""Synthetic negatives for the fused admission and the one-query workspace."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from time import perf_counter_ns as now
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from ..consume.local import Approval, Key
from ..lookup.index import Grants, oracle
from .local import MODES, Once, connect, counted
from .study import Reference, shuffle, tasks


class Single(TestCase):
    def setUp(self):
        self.pool = self.enterContext(ThreadPoolExecutor(1))
        self.source = Reference(887, 9999)
        self.row = oracle(self.source, list(tasks(1))[0], approved=True)
        self.t = Approval("demo", self.row.key.site, 1, True, True, now()+10**10)
        self.args = (self.t, self.row.context, self.row.key, 1, self.row.points, now())

    def test_fusion(self):
        link = connect(self.pool, None, None, self.source, "F", 6)
        link.call("issue", self.t)
        self.assertNotIn("issue", link.accounting())
        link.call("propose", self.t, self.row.context, None)
        self.assertEqual(link.call("demand", *self.args), self.row.expected)
        self.assertEqual(link.call("demand", *self.args), self.row.expected)
        link.call("revoke")
        with self.assertRaises(PermissionError):
            link.call("demand", *self.args)
        result = link.call("close")
        self.assertEqual(result["accepted"], 1)
        self.assertEqual(result["replayed"], 1)
        self.assertEqual(result.get("taken", 0)+result.get("unused", 0), 1)
        self.assertEqual(link.accounting()["offer"][0], 1)

    def test_demand_first(self):
        link = connect(self.pool, None, None, self.source, "F", 6)
        link.call("issue", self.t)
        self.assertEqual(link.call("demand", *self.args), self.row.expected)
        link.call("propose", self.t, self.row.context, None)
        counts = link.call("close")
        self.assertNotIn("offer", link.accounting())
        self.assertEqual(link.missed, 1)
        self.assertEqual(counts["reads"], 1)

    def test_no_pread_without_consent(self):
        link = connect(self.pool, None, None, self.source, "F", 6)
        denied = replace(self.t, observe=False)
        with patch.object(self.source, "read", side_effect=AssertionError("unauthorized")):
            with self.assertRaises(PermissionError):
                link.call("issue", replace(denied, service=False))
            link.call("issue", denied)
            with self.assertRaises(ValueError):
                link.call("propose", denied, self.row.context, None)
            with self.assertRaises(ValueError):
                link.call("demand", *self.args)
        self.assertEqual(link.call("demand", denied, *self.args[1:]), self.row.expected)
        link.call("close")

    def test_scratch_confirm(self):
        rights = Grants(demand=True, preview=True)
        for correct in (False, True):
            site = Once("F", 6, self.source, rights)
            site.issue(self.t)
            index = (self.row.key.method+int(not correct)) % 6
            site.propose(self.t, index)
            answer = site.demand(self.t, index, *self.args[2:])
            self.assertEqual(answer, self.row.expected)
            self.assertEqual(site.meter["reads"], 1 if correct else 2)
            self.assertFalse(site.cache)
            self.assertEqual(site.meter["unused"], int(not correct))
            self.assertEqual(site.meter["taken"], int(correct))

    def test_expiry_in_flight(self):
        rights = Grants(demand=True, preview=True)
        site = Once("F", 6, self.source, rights)
        site.issue(self.t)
        check = site.check
        calls = []

        def expiry(*args):
            calls.append(1)
            if len(calls) == 3:
                rights.preview = False
            return check(*args)

        with patch.object(site, "check", side_effect=expiry):
            site.propose(self.t, self.row.context)
        self.assertEqual(site.meter["unused"], 1)
        self.assertFalse(site.cache)
        self.assertEqual(site.demand(*self.args), self.row.expected)
        self.assertEqual(site.meter["direct"], 1)

    def test_count_ties(self):
        from ..consume.learn import LABELS
        z = np.zeros((2, 65, 65+len(LABELS)), dtype=np.int64)
        self.assertEqual(counted(z), (None,)*6)
        z[1, 9, 65+7] = 3
        self.assertEqual(counted(z)[0], 0)
        z[1, 9, 65+8] = 3
        self.assertIsNone(counted(z)[0])

    def test_workloads(self):
        got = set()
        for i in range(8):
            self.assertEqual(set(shuffle(1048576, 12, i)), set(MODES))
            for t in tasks(i):
                got.add((t.context, t.key, tuple(t.points)))
                self.assertEqual(type(t.key), Key)
        self.assertEqual(len(got), 192)
