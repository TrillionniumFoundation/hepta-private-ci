from fractions import Fraction
from itertools import product
import unittest

from ..direct_flight_period.observed import Observation
from .half import ORDER, State, half, change
from .selection import choice
from .score import PAIRED, extrema, utility


class Implicit(unittest.TestCase):
    def test_model(self):
        losses = {}
        for k in ORDER:
            n = sum(a < b and a//k == b//k for a, b in product(range(24), repeat=2))
            losses[k] = Fraction(7*n, 8*24**2)
            self.assertEqual(losses[k], Fraction(7*(k-1), 384))
        for h in range(385):
            self.assertEqual(change(h), min(ORDER, key=lambda k: h*losses[k]+Fraction(24*70, 10000*k)))
            self.assertEqual(choice("delayed", h, 3, 1), change(3))
            self.assertEqual(choice("delayed", h, None, 0), 4)

    def test_equal_table_different_cost(self):
        class Source:
            def selected(self, q, a):
                return Observation(None, {1: 1} if q == (0, 1) else {}, 0, 0, "toy")
        batches = [[((r, i), 0, i) for i in range(8)] for r in range(24)]
        x = State(0, 8, ((), ((1, 1),))+ ((),)*6)
        y = State(0, 8, ((), (), ((1, 1),))+ ((),)*5)
        for k in ORDER:
            a = half(Source(), x, batches, k, False)
            b = half(Source(), y, batches, k, True)
            cold = half(Source(), x, batches, k, False, True)
            self.assertEqual((a.up, b.up, cold.up), (0, 2, 2))
            self.assertEqual(a.actions, b.actions)
            self.assertEqual(a.end.published, b.end.published)
            self.assertEqual(a.end, cold.end)
            with self.assertRaises(ValueError):
                half(Source(), State(0, 8), batches, k, False)

    def test_short_calendar(self):
        from .score import BILL
        days = [[[i % (7+d), i*2, 10, 24//a+24//b] for i, (a, b) in enumerate(PAIRED)] for d in (0, 1)]
        answer = extrema(days)
        all_paths = {(p, q): utility(days[0][i])+utility(days[1][j])-BILL
                     for i, p in enumerate(PAIRED) for j, q in enumerate(PAIRED)}
        self.assertEqual(answer["unrestricted"], max(all_paths.values()))
        self.assertEqual(answer["first_four"], max(v for (p, q), v in all_paths.items() if p[0] == q[0] == 4))
        self.assertEqual(answer["best_pair"], max(v for (p, q), v in all_paths.items() if p == q))
        self.assertEqual(answer["diagonal"], max(v for (p, q), v in all_paths.items() if p == q and p[0] == p[1]))
