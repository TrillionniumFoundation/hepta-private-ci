from unittest import TestCase
from . import audit as a


class Account(TestCase):
    def test_freeze(self):
        self.assertEqual(a.tariff()[-1],a.Q("192734158943/917504000000"))
        self.assertGreater(a.worst(),a.Q(a.BOUND,2*a.UNIT))

    def test_history_fee(self):
        blank=[[0,0,0,1]]*a.N
        clock={"history":{"control":{"cpu":64*1000*48*a.H}}}
        out=a.summary(blank,0,dict(extra=0,added=0),True,clock)
        self.assertEqual(out["net_sign"],[0,a.N,0])
        self.assertEqual(a.Q(out["certificate"]["net"]),-a.tariff()[-1]/(a.N*64))
        self.assertEqual(out["measured_net"],out["certificate"]["net"])
        self.assertIsNone(a.bounds(a.stats(blank),0,False)["interval"])

    def test_limit(self):
        data=[[a.BOUND*48*32,32,32,1]]*a.N
        ans=a.bounds(a.stats(data),75,True)
        self.assertLess(a.Q(ans["net"]),a.worst())
        with self.assertRaises(ArithmeticError):
            a.stats([[0,0,1,1]]*a.N)
