from fractions import Fraction as Q
from unittest import TestCase

from . import robust as r


class Mix(TestCase):
    def test_probability(self):
        policy=bytes([0,1,2])*16+bytes([0,0,2])
        first=[0,r.S//2,r.S//2,0,0]
        second=first[::-1]
        (lo,hi),_=r.decision(policy,1,[first,second],0)
        expected=Q(1)-Q(1,2**16)
        self.assertTrue(lo==expected<=hi)

    def test_survival(self):
        first=[r.S,0,0]
        second=[0,r.S,0]
        (lo,hi),_=r.duration([first,second],3,10,0)
        self.assertEqual((lo,hi),(10,10))
        (lo,hi),_=r.duration([first,first],3,10,0)
        self.assertTrue(lo==3<=hi)

    def test_zero_event(self):
        # The last row can open at zero under the newly fitted policy.
        policy=bytes([0,1,2])*16+bytes([0,2,2])
        result=r.repeat_after_one(policy,1,[1,1,1,1,1],3)
        self.assertTrue(result["first_reachable"])
        self.assertTrue(result["future"][0]<40*r.t.GRID)
