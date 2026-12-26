"""Synthetic receipt boundaries, no simulator inputs."""
import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from .policy import Checkpoint, Prefix, Rule, State, run, suffix


class Receipts(unittest.TestCase):
    def test_finite_cases(self):
        for mask in range(1024):
            steps = tuple(i for i in range(10) if mask & (1 << i))
            for cut in range(len(steps)+1):
                done = steps[:cut]
                proposal = steps[cut:]
                for rule in Rule:
                    self.assertEqual(suffix(proposal, done, rule), proposal)
                    if done:
                        repeated = (done[-1],)+proposal
                        pair = repeated[:2] == (7, 8)
                        expected = proposal if rule == Rule.RECEIPT and pair else None
                        self.assertEqual(suffix(repeated, done, rule), expected)
        self.assertIsNone(suffix((1, 6), (0, 2), Rule.RECEIPT))
        self.assertIsNone(suffix((7, 8), (7, 8), Rule.RECEIPT))
        self.assertIsNone(suffix((8, 8), (7,), Rule.RECEIPT))

    def test_unknown(self):
        for rule in Rule:
            pending = Checkpoint(None, (1,), State.UNKNOWN)
            for sdk in (True, False):
                outcome = asyncio.run(run(None, pending, rule, sdk=sdk))
                self.assertEqual((outcome.reason, outcome.approvals, outcome.changes),
                                 ("no_receipt", 0, ()))

    def test_failed_call_cannot_confirm(self):
        with patch(__package__+".policy.Site") as cls:
            cls.return_value.change.side_effect = RuntimeError("local abort")
            prefix = Prefix(None)
            with self.assertRaises(RuntimeError):
                prefix.apply(7)
            self.assertEqual(prefix.done, ())

    def test_complete_pair(self):
        view = SimpleNamespace(bits=(0,)*8, count=6, abroad=False, preference=False)
        host = SimpleNamespace(serve=lambda x, cb: ("committed", cb([384])))
        with patch(__package__+".policy.Site") as cls:
            cls.return_value.ask.return_value = view
            state = Checkpoint(None, (7,), State.CONFIRMED)
            blocked = asyncio.run(run(host, state, Rule.STRICT))
            self.assertEqual(blocked.reason, "conflict")
            good = asyncio.run(run(host, state, Rule.RECEIPT))
            self.assertEqual((good.reason, good.changes, good.omitted), ("done", (8,), 1))
            cls.return_value.change.assert_called_once_with(8)

    def test_no_record_no_approval(self):
        self.assertIsNone(suffix((7, 8), (4, 7, 9), Rule.RECEIPT))
        self.assertIsNone(suffix((7, 9), (4, 7), Rule.RECEIPT))
