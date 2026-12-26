from fractions import Fraction as F
import unittest

from . import robust as r


class Saddle(unittest.TestCase):
    def test_equal(self):
        data={x:[F(-1,9)]*4 for x in r.TAGS}
        for mode in ("balanced","three","single","all"):
            bill=r.solve(data,mode)
            self.assertTrue(bill["exact"])
            self.assertEqual(bill["upper"],"-1/9")

    def test_balanced(self):
        data={x:[F(x=="012")]*4 for x in r.TAGS}
        for mode,expected in (("balanced","1/3"),("three","1"),("single","0"),("all","1")):
            bill=r.solve(data,mode)
            self.assertTrue(bill["exact"])
            self.assertEqual(bill["lower"],expected)

    def test_mix(self):
        data={x:[F(int(x[0])==j,2+j) for j in (0,1,2,2)] for x in r.TAGS}
        for mode in ("all","single","three"):
            bill=r.solve(data,mode)
            self.assertTrue(bill["exact"])
            self.assertEqual(bill["lower"],"1/9")
