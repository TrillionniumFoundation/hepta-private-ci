from fractions import Fraction as Q
from unittest import TestCase

from . import stress as s

d=s.d


class Changes(TestCase):
    # At x=0 look again. Any nonzero outcome commits. Final tie stays local.
    policy=bytes([d.LOCAL,d.ASK,d.USE])*s.M+bytes([d.LOCAL,d.LOCAL,d.USE])
    hi=[0,0,0,s.S,0]
    lo=hi[::-1]
    mid=[0,0,s.S,0,0]

    def test_reuse(self):
        result=s.repeated(self.policy,1,[0,2,1,1,0],0)
        self.assertEqual(result["declare"],(Q(1,4),)*2)
        self.assertEqual(result["sent"],(Q(64+2+16,4),)*2)
        self.assertEqual(result["active"],(Q(63,4),)*2)

    def test_no_anticipation(self):
        for step in s.BREAKS:
            high=s.change(self.policy,1,self.hi,self.lo,step,0)
            self.assertEqual(high["past_sent"],(step,step))
            self.assertEqual(high["future_fraction"],(1,1))
            low=s.change(self.policy,1,self.lo,self.hi,step,0)
            self.assertEqual(low["sent"],(1,1))
            self.assertEqual(low["future_fraction"],(0,0))
            later=s.change(self.policy,1,self.mid,self.hi,step,0)
            self.assertEqual(later["active"],((63-step if step<16 else 0),)*2)
            self.assertEqual(later["future_sent"],((64-step if step<16 else 0),)*2)

    def test_overflow(self):
        self.assertEqual(s.event(self.policy,1,-2),(1,0))
        self.assertEqual(s.event(self.policy,1,2),(1,1))
        with self.assertRaises(ArithmeticError):
            s.event(self.policy,1,-3)
