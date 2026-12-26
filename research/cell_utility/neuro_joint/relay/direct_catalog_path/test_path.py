from fractions import Fraction
from itertools import permutations
from random import Random
from unittest import TestCase

from .path import nested,worst,describe


class PathTests(TestCase):
    def test_independent_ceiling(self):
        # Five tasks require B. Seven require both A and C.
        values = [5*int(bool(s&2))+7*int(s&5==5) for s in range(8)]
        x = describe(values,12)
        self.assertEqual(x["static"],[2,5,7])
        self.assertEqual(x["drops"],1)
        self.assertEqual(x["path"],[2,3,7])
        self.assertEqual(x["mean"],22/36)
        self.assertEqual(x["upper"],24/36)
        self.assertEqual(x["gap"],2/36)

    def test_exhaustive(self):
        rng = Random(531)
        for n in range(1,8):
            for _ in range(4):
                values = [rng.randrange(10) for _ in range(1<<n)]
                def all_orders():
                    for order in permutations(range(n)):
                        path = tuple(sum(1<<i for i in order[:k]) for k in range(1,n+1))
                        yield -sum(values[x] for x in path),path[::-1]
                _,reverse = min(all_orders())
                self.assertEqual(nested(values),list(reverse[::-1]))
        with self.assertRaises(ValueError):
            nested([1,1,1])

    def test_rational_rescale(self):
        series = [([0,x,x+1,y],y) for x,y in [(2,7),(1,3),(3,11)]]
        v,d = worst(series)
        self.assertEqual(d,231)
        self.assertEqual([Fraction(x,d) for x in v],
                         [min(Fraction(a[i],m) for a,m in series) for i in range(4)])
