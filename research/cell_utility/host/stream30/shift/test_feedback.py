"""Independent, synthetic local controls, no network, SDK or actual account."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from time import perf_counter_ns as now
from unittest import TestCase
from unittest.mock import patch

from ..amortize.study import Reference
from ..consume.local import Approval
from ..lookup.index import oracle
from .feedback import open_service
from .finite import suffix
from .rule import Rule
from .study import tasks


class Semantics(TestCase):
    def setUp(self):
        self.pool = self.enterContext(ThreadPoolExecutor(1))
        self.source = Reference(947, 83014)
        self.row = oracle(self.source, next(tasks(0, "common")), approved=True)
        self.entry = self.row.context
        self.t = Approval("ticket", self.row.key.site, 1, True, True, now()+10**10)
        self.link = open_service(self.pool, None, None, self.source, "Q")
        self.addCleanup(self.link.call, "close")

    def issue(self, t):
        self.link.call("issue", t)
        self.link.call("propose", t, self.entry, None)

    def demand(self, t):
        self.assertEqual(self.link.call("demand", t, self.entry, self.row.key,
                                      1, self.row.points, now()), self.row.expected)

    def test_no_receipt_until_service(self):
        self.issue(self.t)
        with self.assertRaises(ValueError):
            self.link.complete(terminal=True, approved=True)
        self.demand(self.t)
        with self.assertRaises(ValueError):
            self.link.call("confirm", "other", True, True, self.t.until)
        self.assertTrue(self.link.complete(terminal=True, approved=True))
        self.assertFalse(self.link.complete(terminal=True, approved=True))
        self.demand(self.t)
        self.assertEqual(self.link.receiver.site.meter["confirmed"], 1)

    def test_no_approval_or_completion(self):
        for k, (terminal, approved) in enumerate(((False, True), (True, False))):
            t = replace(self.t, unit=str(k))
            self.issue(t)
            self.demand(t)
            self.assertFalse(self.link.complete(terminal=terminal, approved=approved))
            with self.assertRaises(ValueError):
                self.link.complete(terminal=True, approved=True)
        self.assertFalse(self.link.receiver.site.policy.rule.basis)
        self.assertEqual(self.link.receiver.site.meter["reads"], 2)

    def test_missing_confirmation_and_expiry(self):
        self.issue(self.t)
        self.demand(self.t)
        t = replace(self.t, unit="new")
        self.issue(t)
        self.demand(t)
        self.assertFalse(self.link.call("confirm", t.unit, True, True, 0))
        self.assertFalse(self.link.receiver.site.policy.units)
        self.assertEqual(self.link.receiver.site.meter["spec"], 0)

    def test_withdraw_pending(self):
        self.issue(self.t)
        self.demand(self.t)
        self.assertTrue(self.link.complete(terminal=True, approved=True))
        next_ticket = replace(self.t, unit="next")
        self.issue(next_ticket)
        self.assertTrue(self.link.receiver.site.cache)
        self.assertTrue(self.link.call("forget", self.t.unit))
        self.assertFalse(self.link.receiver.site.cache)
        self.assertFalse(self.link.receiver.site.policy.rule.basis)
        self.demand(next_ticket)
        meter = self.link.receiver.site.meter
        self.assertEqual((meter["unused"], meter["direct"]), (1, 2))

    def test_expired_in_flight(self):
        self.issue(self.t)
        self.demand(self.t)
        self.assertTrue(self.link.complete(terminal=True, approved=True))
        new = replace(self.t, unit="next")
        site = self.link.receiver.site
        check = site.check
        events = []

        def expire(*args):
            events.append(1)
            if len(events) == 3:
                site.policy.units[self.t.unit] = 0
            return check(*args)

        with patch.object(site, "check", side_effect=expire):
            self.issue(new)
        self.assertFalse(site.cache)
        self.assertFalse(site.policy.units)
        self.demand(new)
        self.assertEqual((site.meter["unused"], site.meter["direct"]), (1, 2))

    def test_version_forgets(self):
        self.issue(self.t)
        self.demand(self.t)
        self.assertTrue(self.link.complete(terminal=True, approved=True))
        self.link.call("epoch", 2)
        self.assertFalse(self.link.receiver.site.policy.units)
        self.assertFalse(self.link.receiver.site.policy.rule.basis)

    def test_refused_without_access(self):
        t = replace(self.t, observe=False)
        self.link.call("issue", t)
        with patch.object(self.source, "read", side_effect=AssertionError("unauthorized")):
            with self.assertRaises(ValueError):
                self.link.call("propose", t, self.entry, None)
        self.demand(t)
        self.assertFalse(self.link.complete(terminal=True, approved=True))
        self.link.call("revoke")
        with self.assertRaises(PermissionError):
            self.demand(t)

    def test_common_and_counterexample(self):
        prior = (3, 1, 5, 2, 4, 0)
        r = Rule("H")
        r.confirmed(0, 4, prior)
        self.assertEqual(r.read(1, prior), 2)
        self.assertEqual(suffix((3,)*6, "Q"), (5, 1, 0, 7))
        alternate = (3, 0, 3, 0, 3, 0)
        self.assertEqual(suffix(alternate, "H"), (0, 6, 0, 12))
        self.assertEqual(suffix(alternate, "R"), (3, 3, 0, 9))
        self.assertEqual(suffix(alternate, "S"), (0, 1, 5, 7))

    def test_isolated_entries(self):
        r = Rule("Q")
        r.confirmed(0, 3, ())
        r.confirmed(0, 5, ())
        self.assertEqual(r.read(0, ()), 5)
        self.assertIsNone(r.read(1, ()))
        r.clear()
        self.assertIsNone(r.read(0, ()))
