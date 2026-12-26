"""Coverage threshold and price checks independent of the scoring data."""
from types import SimpleNamespace
import unittest
import numpy as np

from ...service import Result
from ...learn import coverage
from .train import Independent
from .prices import intervals


class Reserve(unittest.TestCase):
    def test_threshold(self):
        x = np.vstack([np.zeros((2, 8), bool), np.eye(8, dtype=bool)])
        service = SimpleNamespace(ask=lambda i: x[i], execute=lambda i, a: Result(True, True, None))
        for k in range(4, 10):
            client = Independent(service, range(10), None, None)
            client.goal = 2**(k-1)
            client.advance(41, 3)
            self.assertEqual(client.lengths, [k+1])
            self.assertEqual(coverage(client.live), client.goal)

    def test_exhaustion(self):
        service = SimpleNamespace(ask=lambda i: np.zeros(8, bool),
                                  execute=lambda i, a: Result(True, True, None))
        client = Independent(service, range(41), None, None)
        client.goal = 256
        client.advance(41, 3)
        self.assertEqual(client.lengths, [41])
        self.assertEqual(coverage(client.live), 1)

    def test_prices(self):
        costs = {"first": (0, 10), "next": (1, 6), "last": (4, 0), "costly": (8, 0)}
        self.assertEqual(intervals(costs), dict(first=["0", "1/4"], next=["1/4", "1/2"],
                                                last=["1/2", "1"]))
