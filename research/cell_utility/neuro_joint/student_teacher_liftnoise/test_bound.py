from fractions import Fraction as Q
import unittest

from . import verify as v

a=v.a


class TestBounds(unittest.TestCase):
    def test_early(self):
        for size in a.SIZES:
            answer,t,worst=v.answers(size)
            self.assertEqual(a.majority(size,a.FLOOR),answer)
            self.assertEqual(a.length(size,False),t)
            self.assertEqual(a.length(size,True),worst)
            self.assertLessEqual(t,worst)
            self.assertLessEqual(worst,size)

    def test_tails(self):
        for prob in (Q(7,10),Q(203,250),Q(9,10),Q(99,100)):
            for n,(law,d) in enumerate(v.laws(prob,40),1):
                gate,top,edge,den=a.critical(prob,n)
                self.assertEqual(d,den)
                self.assertEqual(sum(law[:n-gate+1]),top)
                self.assertEqual(law[n-gate+1],edge)
                self.assertEqual(a.upper(prob,n,gate),(top,edge,den))
                self.assertLessEqual(40*top,d)
                self.assertGreater(40*(top+edge),d)

    def test_reference(self):
        iid=a.scan(a.NULL,a.ALTERNATIVE)
        self.assertEqual(v.verify(a.NULL,a.ALTERNATIVE,iid),209)
        random=a.scan(a.NULL,a.ALTERNATIVE,True)
        self.assertEqual(v.verify(a.NULL,a.ALTERNATIVE,random,True),203)

    def test_symmetry(self):
        self.assertEqual(a.boundary()["null_last_error"],"2/47")
        for tag in ("conditional","worst"):
            self.assertFalse(a.analyze(1,tag)["separated"])
            null,alt=a.parameters(3,tag)
            self.assertGreater(alt,null)
        self.assertEqual(a.payoff(1,1,Q(9,10)),(Q(1,20),Q(-8,25)))
