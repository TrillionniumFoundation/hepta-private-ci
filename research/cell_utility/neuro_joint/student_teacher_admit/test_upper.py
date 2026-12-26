from unittest import TestCase
from fractions import Fraction as Q

from . import upper as u


class Upper(TestCase):
    def test_no_signal(self):
        data=u.frame([1,2],[1,2],16,Q(0))
        for price in (0,1,Q(3,2),1000):
            self.assertEqual(u.charge(data,u.BEFORE,price),price*u.ALPHA)
            self.assertEqual(u.charge(data,u.AFTER,price),price*u.ALPHA)

    def test_order(self):
        h=[100,1]
        i=[1,100]
        data=u.frame(h,i,16,Q(0))
        old=u.b.ceiling(data["model"],Q(u.B),Q(0))[1]
        self.assertEqual(u.charge(data,u.AFTER,0),old)
        for price in (0,2,10,20,100):
            early=u.charge(data,u.BEFORE,price)
            late=u.charge(data,u.AFTER,price)
            self.assertGreaterEqual(early,late)
            # One paid probe then eight always admitted uses if first symbol arrives.
            self.assertGreaterEqual(late,8*Q(99,101)-1)

    def test_search(self):
        root=Q(25,4)
        oracle=lambda x:(x-root)**2
        low,high=u.bracket([oracle(x) for x in u.TRIALS])
        tested=u.refine(oracle,low,high)
        self.assertLess(min(tested.values()),Q(1,1000))
