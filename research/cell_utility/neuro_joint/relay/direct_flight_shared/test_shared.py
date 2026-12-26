from types import SimpleNamespace
import unittest
from ..direct_flight_period.observed import Observation
from ..direct_flight_retry_order.rollout import calendar as previous
from .rollout import RULES, spend, calendar, deploy
from .experiment import anchor


class Toy:
    initial = 1
    setup = {"scans": 10}

    def selected(self, q, arm):
        if arm:
            return Observation(99 if q.valid else None, {}, 1, 5, "transfer")
        return Observation(88, {0: 15}, 1, 1, "direct")


def batches():
    return [[(SimpleNamespace(profile=1, valid=not (j%2)), 1, i) for i in range(8)] for j in range(48)]


class Shared(unittest.TestCase):
    def test_ledger(self):
        for rule in RULES:
            for e, f in ((1, 2), (2, 1)):
                spent = set()
                result = [spend(rule, 0, 0, k, spent) for k in (e, e, f, f)]
                self.assertEqual(result[1], 0)
                self.assertEqual(result[3], 0)
                self.assertEqual(sum(bool(v) for v in result), len(spent))
                self.assertEqual(len(spent), 0 if rule == "none" else 2 if rule.startswith("double") else 1)
        self.assertEqual(spend("even", 4, 0, 1, set()), 1)
        self.assertEqual(spend("even", 4, 1, 1, set()), 0)
        self.assertEqual(spend("odd", 4, 1, 2, set()), 0)

    def test_publish_and_exhaust(self):
        for reverse in (False, True):
            src, cases = Toy(), batches()
            isolated = deploy(src, cases, 0, 1, "joint", reverse)
            combined = deploy(src, cases, 0, 1, "joint_merge", reverse)
            both = deploy(src, cases, 0, 1, "double", reverse)
            self.assertEqual((isolated.end, combined.end, both.end), (1, 7, 7))
            self.assertEqual((isolated.both, combined.both, both.both), (0, 0, 8))
            self.assertEqual((sum(isolated.wins), sum(combined.wins), sum(both.wins)), (8, 8, 16))
            self.assertFalse(isolated.equivalent("joint_merge", 0))
            self.assertTrue(isolated.equivalent("price", 0))
            self.assertEqual((isolated.rounds, combined.rounds, both.rounds), (1, 1, 2))

    def test_cached_equals_direct(self):
        days = [batches()]*12
        src = Toy()
        observed, traces, _ = calendar(src, days, False)
        old, _, _ = previous(src, days, True)
        anchor(observed, old)
        for rule, path in traces.items():
            state = src.initial
            for j, (day, locked) in enumerate(zip(days, path, strict=True)):
                current = deploy(src, day, j, state, rule, True)
                self.assertEqual(current, locked)
                state = current.end
