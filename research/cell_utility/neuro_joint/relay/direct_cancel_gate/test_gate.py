import unittest
from fractions import Fraction as F
from random import Random
from ..direct_cancel_dual.solve import solve
from ..direct_cancel_guard.guard import feasible
from ..direct_cancel_coin.policy import terms
from .gate import test,policy,floor,rounding,packed,native,D,B
from .decide import certify


class Gate(unittest.TestCase):
    def test_family(self):
        for r in (2,3,4):
            for base in (True,False):
                for u in range(4):
                    for n in range(1 if base else 4-u):
                        v = tuple(F(t,3) for t in (u,n,3-u-n))
                        allowed = feasible(base,r,())
                        for fee in (F(0),F(1,100),F(1,20),F(1,2),F(2)):
                            ok,d = test(v,base,r,fee)
                            guaranteed = floor(v,base,r,policy(v,base,r,d))
                            self.assertEqual(guaranteed,min(terms(v,allowed,r,d)))
                            self.assertEqual(guaranteed>fee,ok)
                            if not ok:
                                for i in range(33):
                                    alt = v[0]*i/32
                                    self.assertLessEqual(min(terms(v,allowed,r,alt)),fee)

    def test_strict(self):
        v = F(1,2),F(0),F(1,2)
        self.assertFalse(test(v,True,1,F(1,2))[0])
        self.assertTrue(test(v,True,1,F(49,100))[0])
        v = F(1,10),F(1,5),F(7,10)
        self.assertFalse(test(v,False,2,F(1,20))[0])
        self.assertGreater(solve(v,False,2)["lower"],F(1,20))

    def test_quantization(self):
        gen = Random(1263)
        with native() as lib:
            for r in (1,2,5,4096):
                for base in (True,False):
                    for _ in range(150):
                        u = gen.randint(0,70001)
                        n = 0 if base else gen.randint(0,70001-u)
                        v = tuple(F(t,70001) for t in (u,n,70001-u-n))
                        rounded = rounding(v)
                        p = F(gen.choice([0,1,99,500,20000,gen.randint(0,2*B)]),B)
                        native_result = lib.check_gate(*packed(rounded,base,r,p))
                        self.assertEqual(native_result,int(test(rounded,base,r,p)[0]))
            for row in ((4097,2,0,0,0),(1,3,D,1,0),(2,2,1,1,0),(1,3,0,0,2*B+1),(1,4,0,0,0)):
                self.assertEqual(lib.check_gate(*row),-1)
            self.assertEqual(lib.check_gate(0,2,0,0,0),0)

    def test_remaining(self):
        for base in (True,False):
            for r in range(1,5):
                v = (F(1,2),F(0),F(1,2)) if base else (F(1,3),)*3
                for p in (F(0),F(1,10)):
                    _,_,use,info,_ = certify(v,base,r,p)
                    self.assertFalse(use["path"] and r>1)
                    self.assertFalse(use["grid"] and not use["gate"])
