"""Synthetic end states and an explicit example with late feedback."""
from io import BytesIO
from types import SimpleNamespace
import unittest
import numpy as np

from .... import fit
from ...learn import initial, learn
from ...service import Result
from ..codec import send, receive
from .client import Client, Rule, RULES, certified, AUDIT
from .relay import exchange


class Stop(unittest.TestCase):
    def test_schedules(self):
        self.assertEqual(len({r.label for r in RULES}), 30)
        self.assertEqual(len([r for r in RULES if not r.stop]), 8)
        self.assertEqual({(r.quota, r.cap) for r in RULES if r.label.startswith("H")},
                         {(1, 2), (1, 4), (1, 8), (2, 4), (2, 8), (4, 8)})

    def test_one_end_only(self):
        # One endpoint already has a singleton for every action. Its peer must still receive it.
        base = initial()
        fixed = initial()
        fixed[:, 1:] = False
        self.assertTrue(certified(fixed))
        partial = fixed.copy()
        partial[2, 1] = True
        self.assertFalse(certified(partial))
        for done in (True, False):
            pair = [SimpleNamespace(stdin=BytesIO(), stdout=BytesIO()) for _ in range(2)]
            for p, local, last in zip(pair, (fixed, partial), (done, False)):
                send(p.stdout, "D", base, local, last)
                p.stdout.seek(0)
            bill, versions, merged, proofs = exchange(pair, True)
            self.assertEqual(bill["silent"], 1)
            self.assertEqual(bill["headers"], 4)
            self.assertEqual(len(versions), 1)
            self.assertEqual(proofs[0], proofs[1])
            np.testing.assert_array_equal(merged, fixed)
            for p, local in zip(pair, (fixed, partial)):
                p.stdin.seek(0)
                got, _, _ = receive(p.stdin, "D", local)
                np.testing.assert_array_equal(got, fixed)

    def test_unmessaged_tail(self):
        x = np.vstack([np.zeros(8, bool), np.eye(8, dtype=bool)])
        x = np.vstack([x[:1], x[:1], x[1:]])
        fixed = initial()
        for row in x:
            fixed = learn(fixed, row, fit.hand(row), True)
        self.assertTrue(certified(fixed))
        output = Result(True, True, None)
        audits = []
        def routine(i):
            audits.append(i)
            return x[i], fit.hand(x[i]), output
        server = SimpleNamespace(ask=lambda i: x[i], execute=lambda i, y: output, routine=routine)
        wire, sent = BytesIO(), BytesIO()
        local = learn(initial(), x[0], fit.hand(x[0]), True)
        local = learn(local, x[2], fit.hand(x[2]), True)
        send(wire, "D", local, fixed, False)
        wire.seek(0)
        worker = Client(server, range(len(x)), wire, sent)
        worker.run(Rule("H2_4", 2, 4))
        self.assertEqual(worker.lengths, [3, len(x)-3])
        self.assertEqual(worker.stats["waits"], 1)
        self.assertEqual(audits, [])
        before = sent.tell()
        worker.audit()
        self.assertEqual(worker.stats["teacher"], 2)
        self.assertEqual(worker.stats["passed"], len(x))
        self.assertEqual(sent.tell()-before, AUDIT.size)

    def test_cap(self):
        zero = np.zeros(8, bool)
        mock = SimpleNamespace(ask=lambda i: zero, execute=lambda i, y: Result(True, True, None))
        worker = Client(mock, range(8), None, None)
        worker.advance(2, 4)
        self.assertEqual(worker.lengths, [4])
        self.assertEqual(worker.stats["changes"], 1)
