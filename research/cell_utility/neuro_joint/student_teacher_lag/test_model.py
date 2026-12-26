from fractions import Fraction as Q
from unittest import TestCase

from . import model as a


class Latency(TestCase):
    def test_worst_history(self):
        for lag in range(7):
            for cap in (1,5,12,26,62):
                def lifetime(threshold,n):
                    v=min(n,threshold)
                    return v,v
                # The artificial hard cap has a different reachable set, so this
                # check concerns only the algebraic envelope as a function of r.
                envelope=[min(lag,r)+min(cap,max(0,62-lag-r)) for r in range(63)]
                self.assertEqual(max(envelope),a.exposure(lifetime,lag,cap)[0])
                self.assertEqual(envelope[lag],max(envelope))

    def test_payment(self):
        start=[[0,0] for _ in range(17)]
        start[2]=[a.G]*2
        records=dict(times=start,pilot=[a.G]*2,verify=[a.G]*2,second=[0,0],opening=[a.G]*2)
        for lag in range(7):
            for max_on in (1,4,62):
                life=[[a.G*int(i<max_on)]*2 for i in range(62)]
                bill=a.total(records,life,lag)
                expected=min(62-lag,max_on)
                self.assertEqual(bill["sent"],[(2+lag+expected)*a.G]*2)
                self.assertEqual(bill["active"],[expected*a.G]*2)

    def test_copy(self):
        states=[[0,0]]*2+[[a.G]*2]+[[0,0]]*60
        rho=Q(1,2)
        value=a.dependence(states,1,Q(2),Q(0),rho)
        self.assertEqual(value,Q(1,64))
