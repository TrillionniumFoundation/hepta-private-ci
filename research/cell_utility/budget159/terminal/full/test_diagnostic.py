from fractions import Fraction as F
from itertools import product
import random
import unittest
from .diagnostic import compare, direction, regret, stats
from ..envelope import histogram


class FullCompletion(unittest.TestCase):
    def test_optimal(self):
        rng = random.Random(36547)
        for n in range(1,7):
            for repeat in range(10):
                rows = [(F(1,n),F(rng.randrange(13),6),F(rng.randrange(11),10)) for _ in range(n)]
                best = [direction(p,5) for _,_,p in rows]
                def evaluate(labels):
                    return stats(histogram(rows,labels),F(7,3))
                ref = evaluate(best)
                pool = list(product((4,5),repeat=n))
                self.assertEqual(ref["J"], max(evaluate(labels)["J"] for labels in pool))
                for labels in pool:
                    compare(ref,evaluate(labels),regret(rows,labels))

    def test_endpoints(self):
        for old in (4,5):
            self.assertEqual(direction(F(1,2),old),old)
            self.assertEqual(direction(F(0),old),4)
            self.assertEqual(direction(F(1),old),5)
        for p,act in [(0,0),(-1,4),(2,5)]:
            with self.assertRaises(ValueError):
                direction(p,act)
        with self.assertRaises(ValueError):
            regret([(F(1),0,F(1,2))],[0])

    def test_sharp_slope(self):
        # On 1% of the mass switch a certain failure into a certain success.
        rows = [(F(1,100),0,1),(F(99,100),0,0)]
        best = stats(histogram(rows,[5,4]),F(1))
        old = stats(histogram(rows,[4,4]),F(1))
        self.assertEqual(best["J"]-old["J"],6*regret(rows,[4,4]))
