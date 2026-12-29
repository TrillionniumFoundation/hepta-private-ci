from fractions import Fraction as Q
from itertools import product
import unittest
import early_risk as e


class Decision(unittest.TestCase):
    def test_small_paths(self):
        for weights in e.METHODS.values():
            for bound in (Q(2,5),Q(1,3)):
                horizon = 10
                true = Q(1,4)
                test = e.Test(e.Interval.exact(bound),weights,threshold=3)
                ns = test.boundary(horizon)
                early = [Q(0)]*len(ns)
                for history in product((0,1),repeat=horizon):
                    total = sum(history)
                    prob = true**total*(1-true)**(horizon-total)
                    k = 0
                    for n,y in enumerate(history,1):
                        k += y
                        ratio = sum(w*a**k*((1-bound*a)/(1-bound))**(n-k)
                                    for a,w in zip(e.GRID,weights,strict=True))
                        if ratio>=3:
                            self.assertEqual(n,ns[k])
                            early[k] += prob
                            break
                for exact,v in zip(early,e.stops(ns,e.Interval.exact(true)),strict=True):
                    self.assertLessEqual(v.lo,exact*e.S)
                    self.assertGreaterEqual(v.hi,exact*e.S)

    def test_boundary(self):
        r = e.calculate()
        self.assertEqual(r["fixed"],19967)
        self.assertEqual(r["methods"]["zero"]["boundary"],[19967])
        self.assertEqual(r["methods"]["uniform"]["boundary"][:3],[24854,45609,60057])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            e.Test(e.ONE,e.METHODS["half"])
        with self.assertRaises(ValueError):
            e.Test(e.switch(),(Q(1),)*5)
        with self.assertRaises(ArithmeticError):
            e.Test(e.Interval(1,e.S-1),e.METHODS["zero"]).passes(1,0)


if __name__=="__main__":
    unittest.main()
