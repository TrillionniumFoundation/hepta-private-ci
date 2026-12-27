"""Expiry, retry, cancellation, and delivery order within a single offline fixture."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event
from time import perf_counter_ns as now
from unittest import TestCase
from unittest.mock import patch

from ..amortize.study import Reference
from ..consume.local import Approval
from ..lookup.index import oracle
from ..shift.study import tasks
from .channel import client


class Envelope(TestCase):
    def setUp(self):
        self.pool = self.enterContext(ThreadPoolExecutor(1))
        self.source = Reference(503, 123)
        self.row = oracle(self.source, next(tasks(1, "common")), approved=True)
        self.first = Approval("old", self.row.key.site, 1, True, True, now()+10**10)
        self.second = replace(self.first, unit="new", until=self.first.until+10**10)

    def open(self, method="M"):
        wire = client(self.pool, None, None, self.source, "Q"+method)
        self.addCleanup(wire.call, "close")
        return wire

    def ready(self, w, t):
        w.call("issue", t)
        w.call("propose", t, self.row.context, None)

    def get(self, w, t):
        r = self.row
        self.assertEqual(w.call("demand", t, r.context, r.key, 1, r.points, now()), r.expected)

    def completed(self, method="M", terminal=True, approved=True):
        w = self.open(method)
        self.ready(w, self.first)
        self.get(w, self.first)
        w.finish(terminal=terminal, approved=approved)
        return w

    def test_receipt_distinct(self):
        w = self.completed()
        self.assertEqual(w.receiver.site.meter["confirmed"], 0)
        w.call("issue", self.second)
        with patch.object(w.receiver.site, "issue", side_effect=PermissionError("later refusal")):
            self.assertEqual(w.call("propose", self.second, self.row.context, None), [True, False])
            with self.assertRaises(PermissionError):
                w.flush()
        self.assertEqual(w.accepted, [True])
        with self.assertRaises(PermissionError):
            self.get(w, self.second)

    def test_refusal_does_not_block_service(self):
        for terminal, approved in ((False, True), (True, False)):
            w = self.completed(terminal=terminal, approved=approved)
            self.ready(w, self.second)
            w.flush()
            self.get(w, self.second)
            self.assertEqual(w.accepted, [False])
            self.assertFalse(w.receiver.site.policy.units)
            self.assertEqual(w.receiver.site.meter["reads"], 2)

    def test_idle_explicit_release(self):
        for code in "SAM":
            w = self.completed(code)
            w.flush()
            self.assertEqual(w.details()[:5], [1, 1, 0, 0, 1])
            self.assertEqual(w.receiver.site.meter["confirmed"], 1)
            with self.assertRaises(ValueError):
                w.finish(terminal=True, approved=True)
            with self.assertRaises(PermissionError):
                w.call("demand", replace(self.first, unit="other"), self.row.context,
                       self.row.key, 1, self.row.points, now())

    def test_no_peek_demand_first(self):
        w = self.completed()
        t = replace(self.second, observe=False)
        w.call("issue", t)
        with patch.object(self.source, "read", side_effect=AssertionError("not authorized")):
            with self.assertRaises(ValueError):
                w.call("propose", t, self.row.context, None)
        self.get(w, t)
        self.get(w, t)
        self.assertEqual(w.details()[:3], [1, 1, 0])
        self.assertEqual(w.receiver.site.meter["spec"], 0)
        self.assertEqual(w.receiver.site.meter["replayed"], 1)

    def test_end_of_version(self):
        w = self.completed()
        w.call("epoch", 2)
        self.assertEqual(w.accepted, [True])
        self.assertFalse(w.receiver.site.policy.units)
        self.assertEqual(w.receiver.trace[-1][0], "boundary")
        self.assertEqual(w.receiver.trace[-1][1][1], 1)
        self.assertEqual(w.receiver.site.version, 2)

    def test_canceled_before_delivery(self):
        for code in "SAM":
            w = self.completed(code)
            w.withdraw(self.first.unit)
            self.assertFalse(w.receiver.site.policy.units)
            self.assertEqual(w.dropped, int(code == "M"))
            self.assertEqual(w.accepted, [] if code == "M" else [True])
            self.assertFalse(w.send("confirm", "old", True, True, self.first.until).result(5))
            self.ready(w, self.second)
            self.get(w, self.second)
            self.assertEqual(w.receiver.site.meter["spec"], 0)

    def test_withdraw_during_async(self):
        w = self.open("A")
        self.ready(w, self.first)
        self.get(w, self.first)
        start, release = Event(), Event()
        accepted = w.receiver.site.confirm

        def blocked(*args):
            start.set()
            if not release.wait(5):
                raise AssertionError("not released")
            return accepted(*args)

        with patch.object(w.receiver.site, "confirm", side_effect=blocked):
            w.finish(terminal=True, approved=True)
            self.assertTrue(start.wait(5))
            with ThreadPoolExecutor(1) as actors:
                future = actors.submit(w.withdraw, self.first.unit)
                self.assertFalse(future.done())
                release.set()
                future.result(5)
        self.assertFalse(w.receiver.site.policy.units)
        self.assertEqual(w.accepted, [True])
        self.assertEqual(w.receiver.site.meter["cleared"], 1)

    def test_wrong_scope_and_duplicate(self):
        w = self.completed()
        with self.assertRaises(ValueError):
            w.send("confirm", "wrong", True, True, self.first.until).result(5)
        with self.assertRaises(ValueError):
            w.send("confirm", "old", True, True, self.first.until+1).result(5)
        w.flush()
        self.assertFalse(w.send("confirm", "old", True, True, self.first.until).result(5))
        self.assertEqual(w.receiver.site.meter["confirmed"], 1)

    def test_expiry(self):
        w = self.completed()
        w.receiver.site.clock = lambda: self.first.until+1
        with patch(__package__+".channel.now", return_value=self.first.until+1):
            self.ready(w, self.second)
            w.flush()
        self.get(w, self.second)
        self.assertEqual(w.accepted, [False])
        self.assertFalse(w.receiver.site.policy.units)
        self.assertEqual(w.receiver.site.meter["expired"], 1)
        self.assertEqual(w.receiver.site.meter["reads"], 2)

    def test_same_effective_memory_after_expiry(self):
        active = []
        for mode in "SAM":
            w = self.completed(mode)
            if mode != "M":
                w.flush()
            expired = self.first.until+1
            w.receiver.site.clock = lambda: expired
            with (patch(__package__+".channel.now", return_value=expired),
                  patch("host.stream30.shift.feedback.now", return_value=expired)):
                self.ready(w, self.second)
                w.flush()
                self.get(w, self.second)
                active.append(w.receiver.site.snapshot())
                self.assertEqual(w.receiver.site.meter["spec"], 0)
                self.assertEqual(w.accepted, [mode != "M"])
        self.assertEqual(active, [active[0]]*3)

    def test_tail_has_own_receipt(self):
        w = client(self.pool, None, None, self.source, "QM")
        self.ready(w, self.first)
        self.get(w, self.first)
        w.finish(terminal=True, approved=True)
        self.ready(w, self.second)
        self.get(w, self.second)
        w.finish(terminal=True, approved=True)
        self.assertEqual(w.accepted, [True])
        result = w.call("close")
        self.assertEqual(w.accepted, [True, True])
        self.assertEqual(result["confirmed"], 2)
        self.assertEqual(w.accounting()["carry"][0], 1)
        self.assertEqual(w.accounting()["confirm"][0], 1)
