import unittest
from fractions import Fraction as F
from .certify import solve, check, exact


class Exact(unittest.TestCase):
    def test_fraction(self):
        ans=solve({"a":(2,1,0,0,0),"b":(-1,-6,0,0,0)})
        self.assertEqual(ans["price"][0],"3/7")
        self.assertEqual(ans["margin"],"11/7")

    def test_all_dimensions(self):
        rows={"silent":(10,1,2,3,4)}
        for i in range(4):
            rows[str(i)]=(0,*[-1 if k==i else 0 for k in range(4)])
        answer=solve(rows)
        self.assertEqual(answer["price"],["10/11"]*4)
        self.assertEqual(len(answer["dual"]),5)

    def test_no_strict_win(self):
        rows={"x":(0,1,0,0,1),"y":(2,1,1,0,0)}
        self.assertEqual(solve(rows)["margin"],"0")
        with self.assertRaises(ValueError):
            check(rows,[0]*4,F(2),{"y":F(1)})
        with self.assertRaises(ValueError):
            exact([[1,0,1]],2)
