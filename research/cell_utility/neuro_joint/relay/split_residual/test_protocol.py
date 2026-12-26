from unittest import TestCase

import numpy as np

from ..model import initialize,sigmoid
from ..reduction.tree import readout
from .codec import high,low,merge,packet,ranks,unpack
from .protocol import ABSTAIN,affordable,base_cost,decide,guarantee,quote,run
from .scoring import added,audit,measure


class Split(TestCase):
    def test_packet(self):
        raw = np.roll(np.arange(5*256,dtype=np.uint8),3).reshape(-1,5)
        y = np.zeros_like(raw,dtype=float)
        r = np.ones_like(y)
        for bits in (3,5):
            v = raw&((1<<bits)-1)
            body = packet(v,bits)
            np.testing.assert_array_equal(unpack(body,len(v),bits),v)
            for broken in (body[:-1],body+b"x",b"\xff"*len(body)):
                with self.assertRaises(ValueError):
                    unpack(broken,len(v),bits)
        a,h,top = high(packet(raw>>5,3),y,r)
        b,k = low(packet(raw&31,5),y,r,top)
        np.testing.assert_array_equal(raw,merge(top,packet(raw&31,5)))
        np.testing.assert_array_equal(ranks(b,y,r),raw)
        self.assertTrue(np.all(np.abs(b-a)+k<=h))
        for x,code in ((-1.,0),(0.,128),(1.,255)):
            self.assertTrue((ranks(y+x,y,r)==code).all())

    def test_bound(self):
        for n in (1,2,7,8,9,31,32,127,313,512):
            base = base_cost(n)
            for room in (0,1,28,55,56,300,335,336,492,3008,100000):
                cap = base+room
                for t in (0,1,n//2,n):
                    q = guarantee(base,cap,t)
                    if q:
                        self.assertLessEqual(quote(base,1,q,0,q),cap)
                    if q<t:
                        self.assertGreater(quote(base,1,q+1,0,q+1),cap)
                    m = affordable(base,cap,t,1,q)
                    self.assertGreaterEqual(m,q)
                    if m<t:
                        self.assertGreater(quote(base,1,m+1,0,q),cap)

    def test_ties(self):
        p = initialize(913,2,True,dtype=float)
        x = np.zeros((8,512,5))
        for q in (28,32,35,40,368):
            y,log = run(x,np.ones(8),p,q*512)
            self.assertTrue(np.isin(y,[0,ABSTAIN]).all())
            if q==28:
                self.assertFalse(log["accepted"])
                continue
            self.assertLessEqual(log["debit"],q*512)
            self.assertEqual(log["exact"],log["floor"])
            if q==35:
                self.assertEqual(log["exact"],10)
        with self.assertRaises(ValueError):
            decide(x[0],np.ones(8),p,35*512,lambda request:[])

    def test_replay(self):
        p = initialize(142,2,True,dtype=float)
        v = np.random.default_rng(177).uniform(-1.,1.,(8,825,5))
        v[:,:64] = 0.
        ref = sigmoid(readout(added(v),p)[0])
        a = audit(v,np.ones(8),p,ref)
        self.assertEqual(a["mismatches"],0)
        for q in (32,35,40,368):
            result = measure(v,np.ones(8),p,ref,None,q)
            self.assertEqual(result["disagreements"],0)
            self.assertEqual(result["violations"],0)
            self.assertLessEqual(result["debit"],q*len(ref))
            if q==368:
                self.assertEqual(result["abstain"],0)
