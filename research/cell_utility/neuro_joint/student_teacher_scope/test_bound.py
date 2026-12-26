from fractions import Fraction as Q
from unittest import TestCase
from . import bound as b


class Optimistic(TestCase):
    def test_knots(self):
        example=b.Positive([0,2,4,0,2],[0,3,0,1,3],0,0)
        for k in range(101):
            p=Q(k,100)
            self.assertEqual(example.at(p),example.brute(p))
        self.assertEqual(example.root(Q(0),0),0)
        self.assertEqual(example.root(Q(0),2),Q(1,2))
        self.assertEqual(example.root(Q(0),6),Q(6,7))
        self.assertIsNone(example.root(Q(0),8))

    def test_flat(self):
        example=b.Positive([0,1],[0,1],0,0)
        self.assertEqual(example.root(Q(0),0),Q(1,2))
        self.assertEqual(example.root(Q(2,3),0),Q(2,3))
        self.assertIsNone(example.root(None,0))

    def test_identical(self):
        self.assertEqual(b.direct_limit(dict(deduction="1",pairs=[(-1,3,0,1),(-1,4,1,0)])),Q(2,3))
        self.assertIsNone(b.direct_limit(dict(deduction="2",pairs=[(-1,3,0,1)])))
        self.assertEqual(b.masks_limit([(0,0),(-5,10)],Q(3,4)),Q(3,4))

    def test_unsigned(self):
        # Artificial fixed-payment case in which the optimistic band decreases near zero.
        d=b.Positive([10],[20],1,0)
        self.assertEqual(d.root(Q(0),1),Q(20,29))
        self.assertIsNone(d.root(Q(0),10))
