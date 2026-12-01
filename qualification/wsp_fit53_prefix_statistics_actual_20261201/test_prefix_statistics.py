"""Four new controls, for the new suffix-independent arithmetic only."""
from fractions import Fraction as Q
import itertools
import math
import unittest
import prefix_statistics as S

def exact(n, k, p):
    a, b, _ = S.tail_numbers(n, k, p, {}, lambda: None)
    return Q(a, b)

class PrefixControls(unittest.TestCase):
    def test_tail_closed_form_and_zero_power(self):
        for p in (Q(1, 100), Q(1, 2)):
            for n in range(1, 10):
                for k in range(n + 1):
                    expected = sum((w * r**k * ((1-r*p)/(1-p))**(n-k)
                                    for r,w in zip((Q(0),Q(1,4),Q(1,2),Q(3,4)),
                                                   (Q(1,2),Q(1,4),Q(1,8),Q(1,8)))), Q())
                    self.assertEqual(exact(n,k,p), expected)
        self.assertGreater(exact(600,0,Q(1,100)),160)
        self.assertLess(exact(1,1,Q(1,100)),1)

    def test_all_paths_first_crossing_ville(self):
        # Exact probability over every path, not a randomized simulation.
        for true_p in (Q(1,2),Q(3,4)):
            crossed = Q()
            for path in itertools.product((0,1), repeat=8):
                k = 0
                hit = False
                for n,z in enumerate(path,1):
                    k += z
                    hit |= exact(n,k,Q(1,2)) >= 4
                if hit:
                    crossed += true_p**k * (1-true_p)**(8-k)
            self.assertGreater(crossed,0)
            self.assertLessEqual(crossed,Q(1,4))

    def test_non_dyadic_count_and_represented_threshold(self):
        v = [-0.05, math.nextafter(-0.05,-math.inf), 0.25]
        r = S.summarize(v,"OOD",{},lambda:None)
        expected = sum(map(Q.from_float,v),Q())/3
        self.assertEqual(r["mean_exact"],S.rational(expected))
        self.assertEqual(r["bad_tail_count"],1)
        self.assertEqual(r["positive"]+r["negative"]+r["zero"],3)
        self.assertEqual(r["n"],3)

    def test_no_partial_family_or_invalid_words(self):
        with self.assertRaises(ValueError): S.evaluate({})
        with self.assertRaises(ValueError):
            S.evaluate({k:[0.0] for k in S.FAMILY})
        for value in (float("nan"),float("inf"),True,4.0):
            with self.assertRaises(ValueError):
                S.summarize([value],"IID",{},lambda:None)

if __name__ == "__main__":
    unittest.main()

