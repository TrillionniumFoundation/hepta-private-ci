"""Direct acceptance checks around real queue boundaries. Synthetic services only."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event
from time import perf_counter_ns as now
from unittest import TestCase
from unittest.mock import patch

from ..amortize.study import Reference
from ..consume.local import Approval
from ..crossover.study import tasks
from ..lookup.index import oracle
from .channel import Front
from .study import order


class Admission(TestCase):
    def setUp(self):
        self.pool = self.enterContext(ThreadPoolExecutor(1))
        self.source = Reference(965, 407)
        self.row = oracle(self.source, next(tasks(0, "common")), approved=True)
        self.a = Approval("one", self.row.key.site, 1, True, True, now()+10**10)
        self.b = replace(self.a, unit="two", until=self.a.until+10**10)

    def offer(self, w, ticket):
        w.call("propose", ticket, self.row.context, None)

    def demand(self, w, t):
        row = self.row
        self.assertEqual(w.call("demand", t, row.context, row.key, 1, row.points, now()), row.expected)

    def one(self, code="QE"):
        w = Front(self.pool, None, None, self.source, code)
        self.addCleanup(w.release)
        self.addCleanup(w.call, "close")
        w.call("issue", self.a)
        self.offer(w, self.a)
        self.demand(w, self.a)
        w.finish(terminal=True, approved=True)
        return w

    def test_early_registration(self):
        w = self.one()
        with patch.object(self.source, "read", side_effect=AssertionError("registration read")):
            w.call("issue", self.b)
            w.flush()
            self.assertEqual(w.accepted, [True])
            self.assertEqual(w.site.meter["reads"], 1)
        self.offer(w, self.b)
        self.demand(w, self.b)
        w.finish(terminal=True, approved=True)
        w.flush()
        self.assertEqual(w.measure()[3], 0)
        self.assertEqual(w.accounting()["propose"][0], 1)
        self.assertEqual(w.details()[:3], [2, 2, 1])

    def test_no_observation(self):
        w = self.one()
        with patch.object(self.source, "read", side_effect=AssertionError("not authorized")):
            with self.assertRaises(PermissionError):
                w.call("issue", replace(self.b, service=False))
            t = replace(self.b, observe=False)
            w.call("issue", t)
            w.flush()
            with self.assertRaises(ValueError):
                self.offer(w, t)
        self.demand(w, t)
        w.finish(terminal=True, approved=True)
        w.flush()
        self.assertEqual(w.accepted, [True, False])
        self.assertEqual(w.site.meter["spec"], 0)

    def test_distinct_receipts(self):
        w = self.one()
        with patch.object(w.site, "issue", side_effect=PermissionError("no approval")):
            w.call("issue", self.b)
            with self.assertRaises(PermissionError):
                w.flush()
        self.assertEqual(w.accepted, [True])
        with self.assertRaises(PermissionError):
            self.demand(w, self.b)

    def test_withdrawal_isolation(self):
        w = self.one()
        begun, blocked, resumed = Event(), Event(), Event()
        confirm = w.site.confirm
        drain = w.flush

        def wait_for_completion(*args):
            begun.set()
            if not resumed.wait(8):
                raise RuntimeError("not resumed")
            return confirm(*args)

        def withdraw_boundary():
            blocked.set()
            return drain()

        with patch.object(w.site, "confirm", side_effect=wait_for_completion):
            w.call("issue", self.b)
            self.assertTrue(begun.wait(5))
            with patch.object(w, "flush", side_effect=withdraw_boundary), ThreadPoolExecutor(1) as actors:
                pending = actors.submit(w.withdraw, self.a.unit)
                try:
                    self.assertTrue(blocked.wait(5))
                    with self.assertRaises(PermissionError):
                        self.offer(w, self.b)
                    with self.assertRaises(PermissionError):
                        self.demand(w, self.b)
                finally:
                    resumed.set()
                pending.result(5)
        self.assertFalse(w.site.policy.units)
        self.offer(w, self.b)
        self.demand(w, self.b)
        self.assertEqual(w.site.meter["spec"], 0)

    def test_signal_arrives_before_read(self):
        w = self.one("QE+")
        w.call("issue", self.b)
        w.flush()
        with self.assertRaises(ValueError):
            self.demand(w, replace(self.b, unit="other"))
        self.assertFalse(w.flag.is_set())
        begun, resumed = Event(), Event()
        original = w.site.policy.read

        def pause(*args):
            begun.set()
            if not resumed.wait(8):
                raise RuntimeError("not resumed")
            return original(*args)

        with patch.object(w.site.policy, "read", side_effect=pause):
            guess = w.submit("propose", self.b, self.row.context, None)
            self.assertTrue(begun.wait(5))
            task = w.submit("demand", self.b, self.row.context, self.row.key, 1, self.row.points, now())
            resumed.set()
            guess.result(5)
            self.assertEqual(task.result(5), self.row.expected)
        self.demand(w, self.b)
        self.assertEqual(w.site.meter["reads"], 2)
        self.assertEqual(w.canonical()[1], [1, 2, 1, 0, 0])
        self.assertEqual(w.site.meter["replayed"], 1)

    def test_expiry_before_admission(self):
        w = self.one()
        expired = self.a.until+1
        w.site.clock = lambda: expired
        with patch("host.stream30.envelope.channel.now", return_value=expired):
            w.call("issue", self.b)
            w.flush()
            self.offer(w, self.b)
        self.demand(w, self.b)
        self.assertEqual(w.accepted, [False])
        self.assertFalse(w.site.policy.units)

    def test_version_boundary(self):
        w = self.one()
        w.call("epoch", 2)
        self.assertEqual(w.accepted, [True])
        self.assertFalse(w.site.policy.units)
        self.assertEqual(w.accounting()["confirm"][0], 1)

    def test_program_size(self):
        n = sum(48*len(order(i, k, d)) for i in range(6) for d in (0, 12)
                for k in ("common", "separate"))
        self.assertEqual(n, 16128)
