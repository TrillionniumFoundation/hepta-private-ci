from fractions import Fraction as F
from itertools import product
import unittest
from . import line as l


class TestCosts(unittest.TestCase):
    def test_thresholds(self):
        for masses in product(((F(1),F(0)),(F(0),F(3)),(F(1),F(2)),(F(1),F(1))),repeat=3):
            edge = l.envelope(l.options("a",masses))
            for i in range(17):
                price = F(i,4)
                value = max(sum(c*(4*a-b-price*(a+b)) for c,(a,b) in zip(mask,masses))
                            for mask in product((0,1),repeat=3))
                self.assertEqual(l.at(edge,price)[0],value)

    def test_boundaries(self):
        z,t,w = F(0),F(2),F(4)
        self.assertIsNone(l.positive(z,w,F(-1),z))
        self.assertEqual(l.positive(z,w,F(1),F(-1)),(z,t,True,False))
        self.assertEqual(l.positive(z,w,z,F(1)),(z,w,False,True))
        self.assertEqual(l.common([(z,t,True,False)],[(t,w,False,True)]),[])

    def test_no_positive(self):
        a = l.envelope([(F(0),F(0),"u")])
        self.assertEqual(l.intervals(a,a)["positive"],[])
