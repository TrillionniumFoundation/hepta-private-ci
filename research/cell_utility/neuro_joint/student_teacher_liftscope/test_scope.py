"""Exercise known cases, exact finite tails, refusal and selection counterexamples."""
from fractions import Fraction as Q
import unittest

from . import power as t
from . import coverage

p=t.p


class TestScope(unittest.TestCase):
    def test_slot_fees(self):
        c=p.Channel()
        self.assertEqual(p.response("F","F",0,c).read,1)
        self.assertEqual(p.response("L","L",1,c).read,1)
        self.assertEqual(p.response("L","L",0,c).read,2)
        self.assertEqual(p.response("X","F",0,c).value(4,c),-p.PAY)
        self.assertEqual(p.response("FLX","F",0,p.Channel(missing=1)).reject,1)
        for j in (0,1):
            for code in p.available(c,True):
                for q in (Q(0),Q(1,2),Q(1)):
                    row=p.case(code,q,j,c)
                    self.assertEqual(row.hit+row.wrong+row.reject,1)
                    self.assertLessEqual(row.read,2)

    def test_anonymous(self):
        for loss in p.PENALTY:
            for ask in (False,True):
                channel=p.Channel()
                expected=max(-p.PAY,Q(1-loss,2)-2*p.PAY)
                if ask:
                    expected=max(expected,Q(9-loss,10)-Q(13,100))
                result=p.best((Q(0),Q(1)),loss,channel,ask)
                self.assertEqual(Q(result["worst"]),expected)
                restricted=p.best((Q(0),Q(1)),loss,channel,ask,True)
                if not ask:
                    self.assertEqual(Q(restricted["slot_worst"]),-p.PAY)
                else:
                    self.assertEqual(Q(restricted["slot_worst"]),expected-Q(1,125))
        self.assertEqual(p.best(p.CUTS["direct"],0,p.Channel(),True)["code"],("F","F"))

    def test_tails(self):
        for loss in p.PENALTY:
            for cost in t.CENTERS:
                null=t.threshold(loss,cost)
                proof=t.frontier(loss,cost)
                end=proof["first_power"]
                self.assertEqual(end-1,proof["earlier_rows"])
                for n in range(end+1):
                    k=t.cutoff(n,null)
                    self.assertLessEqual(t.tail(n,k,null),t.ALPHA)
                    self.assertGreater(t.tail(n,k-1,null),t.ALPHA)
                    power=t.tail(n,max(k,1+n//2),Q(9,10))
                    self.assertEqual(power>=t.POWER,n==end)
                for n in (0,4,16,64,128):
                    for v in (0,null,1-null,Q(1,2),1):
                        row=t.evaluate(n,Q(v),loss,cost)
                        self.assertLessEqual(Q(row["bad"]),2*t.ALPHA)
        self.assertEqual(t.reuse(Q(1),Q(2)),3)
        self.assertIsNone(t.reuse(Q(0),Q(2)))

    def test_bad_cases(self):
        cases=t.failures()
        self.assertGreater(Q(cases["duplicate"]["one_tail"]),t.ALPHA)
        self.assertLessEqual(Q(cases["duplicate"]["claimed_independent"]),t.ALPHA)
        self.assertLess(Q(cases["selection"]["deployment"]["net"]),0)
        self.assertLess(Q(cases["drift"]["next"]["net"]),0)
        self.assertLess(Q(cases["shared_answer"]["conditional"]["net"]),0)

    def test_parser(self):
        ids=("r1","r2","r3")
        self.assertEqual(coverage.classify("Please cancel r2, not r1.",ids),("correction","r2","r1"))
        self.assertEqual(coverage.classify("Please cancel one booking, r1 or r2.",ids),("either","r1","r2"))
        self.assertIsNone(coverage.classify("Please cancel both r1 and r2.",ids))
        self.assertIsNone(coverage.classify("Please cancel r11.",ids))
