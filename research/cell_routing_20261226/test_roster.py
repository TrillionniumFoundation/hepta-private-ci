from fractions import Fraction as F
from itertools import combinations, permutations
from math import factorial
import unittest

from roster import Signal, Record, control, visibility, outcome, FIELDS


class TestRoster(unittest.TestCase):
    def test_fixed_budget(self):
        for n in range(1,6):
            for g in range(1,n+1):
                for target in combinations(range(n),g):
                    for b in range(n+1):
                        a = sum(set(target)<=set(order[:b]) for order in permutations(range(n)))
                        self.assertEqual(visibility(n,g,b), F(a,factorial(n)))

    def test_no_peek(self):
        calls = []
        def observe(i):
            calls.append(i)
            if i > 1:
                self.fail("opened after stop")
            return Signal(True,i==1,False,False)
        self.assertEqual(control(5,observe,"named"),2)
        self.assertEqual(calls,[0,1])
        with self.assertRaises(ValueError):
            control(5,lambda _:1,"named")

    def test_success_decomposition(self):
        x = Signal(True,False,False,False)
        a = Record("one","red",x)
        b = Record("two","blue",x)
        c = Record("else",None,Signal(False,False,False,False))
        def result(rows):
            return dict(zip(FIELDS,outcome({"one":{"red","grey"},"two":{"blue"}},rows),strict=True))
        self.assertEqual(result([a,c])["missing"], 1)
        self.assertEqual(result([a,b,c])["queries"], 2)
        self.assertEqual(result([a,b,c])["hits"], 1)
        self.assertEqual(result([a,b,c])["full"], 0)
        self.assertEqual(result([b,c])["off_reads"], 1)
        self.assertEqual(result([Record("one","green",x),b])["wrong"], 1)
        with self.assertRaises(ValueError):
            result([a,a])


if __name__ == "__main__":
    unittest.main()
