from itertools import combinations
from random import Random
from unittest import TestCase
from . import capacity as a


def brute(rows):
    best = None
    def value(group):
        return max(map(sum,zip(*(rows[i] for i in group),strict=True)))
    for g in combinations(range(6),2):
        left = sorted(set(range(6))-set(g))
        for h in combinations(left,2):
            result = value(g)+value(h)+value(set(left)-set(h))
            if best is None or result>best:
                best = result
    return best


class Exact(TestCase):
    def test_small(self):
        rng = Random(26122691)
        for _ in range(36):
            rows = [[rng.randrange(-4,9) for _ in range(8)] for _ in range(6)]
            picked,score,certificate = a.optimize(rows)
            self.assertEqual(score,brute(rows))
            for _ in range(3):
                rng.shuffle(rows)
                groups,prices = a.locate(rows,picked,score)
                self.assertEqual(tuple(map(len,groups)),(2,2,2))

    def test_ties_and_domination(self):
        rows = [[4,4,-1,1]]*6
        choices,score,note = a.optimize(rows)
        self.assertEqual((choices,score,note["kept"]),((0,0,0),24,1))
