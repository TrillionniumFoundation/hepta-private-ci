from fractions import Fraction as Q
from unittest import TestCase

from . import bound as b


class Bound(TestCase):
    def test_shift(self):
        high=10**13
        h=[1,high,3,5,17]
        i=[high,1,5,17,3]
        m=b.split(h,i,16)
        denominator=sum(h)
        columns=m["points"]
        direct=[Q(0)]*len(columns)
        step=lambda z:max(0,48-5*z,12-z)
        charges=[b.t.g.ceil(b.S*step(z)) for z in columns]
        avg=b.average(m,charges)
        for j,z in enumerate(columns):
            direct[j]=sum(a*step(z*v/a) for a,v in zip(h,i,strict=True))/denominator
            self.assertGreaterEqual(Q(avg[j],b.S),direct[j])
            self.assertLess(Q(avg[j],b.S)-direct[j],1)

    def test_price(self):
        entry=[10,10,7,3,0]
        prices=[0,2,3,5,7]
        self.assertEqual(b.dual(entry,prices,prices+[9]),[min(entry[j]+prices[j]-prices[i] for j in range(i,5))
                                                       for i in range(5)])

    def test_equal(self):
        m=b.split([1,3,5],[1,3,5],16)
        self.assertEqual(b.ceiling(m,Q(8),Q(0)),{1:0,2:0})

    def test_budget(self):
        m=b.split([999,1],[1,999],16)
        self.assertEqual(b.ceiling(m,Q(0),Q(0)),{1:0,2:0})
        # One probe and at most four contiguous uses, when the first signal is favorable.
        values=b.ceiling(m,Q(4),Q(0))
        self.assertGreaterEqual(values[1],4*Q(998,1000)-1)
        self.assertGreaterEqual(values[2],2*(4*Q(998,1000)-1))
