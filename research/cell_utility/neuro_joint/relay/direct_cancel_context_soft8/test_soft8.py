from unittest import TestCase
from fractions import Fraction as F
from ..direct_cancel_read.task import Case,CLOCK
from ..direct_cancel_context8.ledger import Context
from .witness import (pack,unpack,distribute,allowance,BYTE,UNIT,BILL,Q,WEIGHT,MASS,
                      bound)
from .barrier import propose
from .replay import slots,gram


A,B = (Q,0,0),(0,Q,0)


def scenario(options,y):
    empty = [[0]*4 for i in range(4)]
    return 0,[gram(options,y)]+[empty]*7


class Test(TestCase):
    def test_clock(self):
        case = Case((("a","2024-05-14"),("b",CLOCK.date().isoformat())),2,True,False,False)
        c = Context()
        i = slots(c,[A,B,A,B],case)
        self.assertEqual([i[k] for k in ("none","before","today","base","multiple")],[0,1,1,1,1])

    def test_bill(self):
        w = [[0,0,0,WEIGHT],[WEIGHT,0,0,0]]*4
        self.assertEqual(distribute(w),BILL)
        self.assertEqual(unpack(pack(w)),w)
        with self.assertRaises(ValueError):
            unpack(bytes(71))
        with self.assertRaises(ValueError):
            unpack(b"\xff"*72)
        with self.assertRaises(ValueError):
            pack([[WEIGHT,0,1,-1]]*8)
        row = dict(panels=2,joint=1656,points=[0]*4,standalone=[736,1288,1000,1800])
        self.assertEqual(allowance(row,"carry"),-(1656-736+BILL*2)*BYTE)
        self.assertEqual(allowance(row,"matched"),0)

    def test_adversarial_scope(self):
        # Each scenario has a different perfect endpoint. A single drawn endpoint
        # fails one scenario with loss 2. The worst scenario expectation can be 1.
        cases = [scenario([A,B,A,B],label) for label in ("refer","decline")]
        for mode,exact in (("sample",F(-1)),("average",F(-1,2))):
            r = propose(cases,mode)
            low = F(r["lower"],UNIT*WEIGHT**2)
            high = F(r["upper"],UNIT*WEIGHT**2*MASS)
            self.assertLessEqual(low,exact)
            self.assertLessEqual(exact,high)
            self.assertLess(high-low,F(1,10**5))
            self.assertGreater(min(r["dividends"]),0)
        w = [[WEIGHT,0,0,0]]*8
        self.assertEqual(bound(cases,"sample",w,[MASS,0])["lower"],-2*UNIT*WEIGHT**2)

    def test_degenerate(self):
        cases = [scenario([A]*4,"refer")]*3
        for mode in ("sample","average"):
            out = propose(cases,mode)
            self.assertEqual((out["lower"],out["upper"]),(0,0))
            self.assertEqual(out["dividends"],[0,0,0])

    def test_direct_loss(self):
        x = [1,20000,101,WEIGHT-20102]
        w = [x]*8
        options = [A,B,(1,2,Q-3),(Q//2,0,Q//2)]
        cases = [scenario(options,"confirm")]
        u = [sum(row[i]*p for p,row in zip(x,options,strict=True)) for i in range(3)]
        cost = sum((v-WEIGHT*Q*int(i==2))**2 for i,v in enumerate(u))
        r = bound(cases,"average",w,[MASS])
        self.assertEqual(r["lower"],-3125*cost)
        self.assertEqual(r["lower"]-r["dividends"][0],bound(cases,"sample",w,[MASS])["lower"])
        with self.assertRaises(ValueError):
            bound(cases,"sample",w,[MASS-1])
