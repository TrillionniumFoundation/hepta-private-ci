from unittest import TestCase
from fractions import Fraction as F
from random import Random
from ..direct_cancel_delivery.service import MODES,S,exact,certificate
from ..direct_cancel_gate.gate import policy
from .compare import normalize,direct,interval,bounded,LIMITS


class Tests(TestCase):
    def test_widths(self):
        rng = Random(826312)
        for j in range(2500):
            base = bool(j%2)
            b = rng.choice((1,3,1000,4096,2**42+1,2**86-1,2**130+7))
            u = rng.randrange(b+1)
            n = 0 if base else rng.randrange(b-u+1)
            q = tuple(F(i,b) for i in (u,n,b-u-n))
            r = rng.randint(1,8)
            p = F(rng.choice((0,1,5,10,11,200,rng.randint(0,200))),100)
            s = rng.randint(1,16)
            mode = rng.choice(MODES)
            x = normalize(q,base,r,p,s,mode)
            a,w,v,bits = direct(x)
            t,f,g,width = interval(x)
            expect,delta = exact(q,base,r,p,F(s,16),mode)
            self.assertEqual(a,expect)
            if a:
                self.assertEqual(F(w,v),delta)
            if t is not None:
                self.assertEqual(a,t)
                if t and j<250:
                    self.assertGreater(certificate(q,base,r,p,F(s,16),mode,policy(q,base,r,F(f,g))),0)
            for limit in LIMITS:
                route,answer = bounded((a,w,v,bits),(t,f,g,width),limit)
                if answer is not None:
                    self.assertEqual(answer,a)
                if route=="unresolved":
                    self.assertGreater(bits,limit)

    def test_ties(self):
        q = (F(1,2),F(0),F(1,2))
        for mode in MODES:
            for s in S:
                for sign in (-1,0,1):
                    x = normalize(q,True,1,F(s,32)+sign*F(1,10**12),s,mode)
                    self.assertEqual(direct(x)[0],sign<0)
                    self.assertIn(interval(x)[0],(None,sign<0))

    def test_ambiguous(self):
        q = F(1,10**15),F(0),1-F(1,10**15)
        x = normalize(q,True,2,F(0),16,0)
        self.assertEqual(interval(x)[0],None)
        self.assertTrue(direct(x)[0])
        self.assertEqual(bounded(direct(x),interval(x),64),("unresolved",None))
        self.assertEqual(bounded(direct(x),interval(x),256),("fallback",True))
