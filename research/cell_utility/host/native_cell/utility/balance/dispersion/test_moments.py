from fractions import Fraction as F
from itertools import product
import unittest

from .exhaust import verify
from .moments import crossed,own,same_law
from .train import diagnostics


class Formula(unittest.TestCase):
    def test_sign_changes(self):
        a = [(2,0),(2,0),(2,2),(2,2)]
        b = a[::-1]
        self.assertEqual(own(a,4).gain,F(1,27))
        self.assertEqual(own([(2,1)]*4,4).gain,-F(1,36))
        self.assertEqual(own([(2,0)]*4,4).gain,0)
        self.assertEqual(crossed(a,b,4).gain,-F(1,27))
        self.assertEqual(crossed(a,a,4).gain,F(1,27))

    def test_unequal(self):
        a = [(3,0),(4,2),(5,1),(2,1),(2,2),(2,1)]
        n,_ = verify(a,a[::-1],4)
        self.assertGreater(n,0)
        with self.assertRaises(ValueError):
            same_law(a,6,3)

    def test_differences(self):
        for fixed in product(range(3),repeat=3):
            a = [(2,s) for s in fixed]
            b = a[::-1]
            v = [own([*a,(2,i)],4).coefficient for i in range(3)]
            w = [crossed([*a,(2,i)],[*b,(2,j)],4).coefficient for i,j in product(range(3),repeat=2)]
            self.assertLessEqual(max(v)-min(v),F(1,4))
            self.assertLessEqual(max(w)-min(w),F(1,4))

    def test_leave_one(self):
        rows = [(2,i%3) for i in range(18)]
        result = diagnostics(rows,rows[::-1])
        for item in result["designs"].values():
            self.assertLessEqual(*item["leave_one"])
            self.assertAlmostEqual(item["gain"],item["variance_narrow"]-item["variance_wide"])


if __name__ == "__main__":
    unittest.main()
