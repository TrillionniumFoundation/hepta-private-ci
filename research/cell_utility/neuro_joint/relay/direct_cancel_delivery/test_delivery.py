from fractions import Fraction as F
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase
from ..direct_cancel_gate.gate import policy,test
from .native import build,Trial
from .service import (exact,reference,frame,S,MODES,D,UNIT,ROW,certificate,
                      native_action,rounded,worst)


class Verify(TestCase):
    def test_delivery(self):
        for r in range(1,5):
            for base in (True,False):
                prior = (F(1,3),F(0),F(2,3)) if base else (F(1,5),F(1,5),F(3,5))
                for p in (F(0),F(1,20),F(1,2)):
                    for s in S:
                        for mode in MODES:
                            rho = F(s,16)
                            ok,d = exact(prior,base,r,p,rho,mode)
                            gross = certificate(prior,base,r,p,rho,mode,policy(prior,base,r,d))
                            self.assertEqual(gross>0,ok)
                            if mode==2 and rho<=1-F(1,r):
                                self.assertFalse(ok)
                            if rho==1:
                                self.assertEqual(ok,test(prior,base,r,p)[0])
                            if not ok:
                                for i in range(9):
                                    rule = policy(prior,base,r,prior[0]*i/8)
                                    self.assertLessEqual(certificate(prior,base,r,p,rho,mode,rule),0)
                            b = frame(prior,base,r,p,s,mode)
                            act = native_action(prior,base,r,b)
                            if act:
                                self.assertGreater(certificate(prior,base,r,p,rho,mode,act),0)

    def test_worst(self):
        for n in (1,2,3):
            for gains in product((F(-1,4),F(0),F(1,2)),repeat=n):
                rho = F(1,2)
                def value(weights):
                    return sum(x*y for x,y in zip(weights,gains))/n
                values = list(product((F(0),rho,F(1)),repeat=n))
                for i in MODES:
                    self.assertEqual(worst(gains,rho,i),min(value(v) for v in values if
                        (max(v)==min(v) and min(v)>=rho,min(v)>=rho,sum(v)>=n*rho)[i]))

    def test_compiled(self):
        rng = Random(17521)
        with TemporaryDirectory() as d:
            fns,_,_ = build(Path(d))
            def compare(b,room=8):
                expected = reference(b,room)
                for fn in fns.values():
                    Trial(b,room).invoke(fn,expected)
            good = ROW.pack(1,2,16,0,D//2,0,UNIT//2)
            self.assertEqual(reference(good),(1,None))
            for i in range(13):
                compare(good[:i])
            compare(good+b"x")
            for room in (0,7,9,32):
                compare(good,room)
            for offset,v in ((0,0),(0,9),(1,1),(1,4),(2,0),(2,17),(3,3),(4,D+1),(5,1),(6,2*UNIT+1)):
                args = list(ROW.unpack(good))
                args[offset] = v
                b = ROW.pack(*args)
                self.assertEqual(reference(b),(100,None))
                compare(b)
            for i in range(3000):
                u = rng.randint(0,D)
                k = rng.choice([2,3])
                n = rng.randint(0,D-u) if k==3 else 0
                b = ROW.pack(rng.randint(1,8),k,rng.randint(1,16),rng.randrange(3),u,n,
                             rng.choice([0,1,UNIT//2,2*UNIT,rng.randint(0,2*UNIT)]))
                compare(b)
