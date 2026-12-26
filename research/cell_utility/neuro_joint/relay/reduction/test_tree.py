from unittest import TestCase

import numpy as np

from ..model import forward as dense, gradient, initialize, sigmoid
from .tree import BITS, LEVELS, STAR, backward, decode, encode, forward, limits, parts, quantized, reduce


class Tree(TestCase):
    def setUp(self):
        rng = np.random.default_rng(120)
        self.x = rng.normal(size=(57,320))
        self.y = rng.integers(0,2,len(self.x))
        self.p = initialize(445,2,True,dtype=np.float64)

    def test_tree_gradient(self):
        p = self.p
        expected,cache = dense(p,self.x,None)
        derivative = gradient(p,cache,expected,self.y)
        for rounds in (LEVELS,STAR):
            score,tape,size = forward(self.x,p,rounds)
            np.testing.assert_allclose(score,expected,atol=1e-13,rtol=0.)
            d,reply = backward(p,tape,score,self.y)
            self.assertEqual((size,reply),(len(score)*280,)*2)
            for k,w in d.items():
                np.testing.assert_allclose(w,derivative[k],atol=1e-13,rtol=0.)

    def test_missing_payload(self):
        _,values = parts(self.x,self.p)
        with self.assertRaises(ValueError):
            reduce(values,LEVELS[:-1])
        with self.assertRaises(ValueError):
            reduce(values,(LEVELS[0],*LEVELS))

    def test_signed_pack(self):
        for n in BITS:
            q = 2**(n-1)-1
            rows = np.array([[-q,-1,0,1,q]])
            raw = encode(rows,n)
            self.assertEqual(len(raw),(n*5+7)//8)
            np.testing.assert_array_equal(decode(raw,n,1),rows)
            with self.assertRaises(ValueError):
                encode(rows-1,n)
            with self.assertRaises(ValueError):
                decode(raw[:-1],n,1)
            invalid = (q+1).to_bytes(len(raw),"little")
            with self.assertRaises(ValueError):
                decode(invalid,n,1)
            if n%8:
                with self.assertRaises(ValueError):
                    decode(raw[:-1]+b'\xff',n,1)

    def test_quant_bound(self):
        _,values = parts(self.x,self.p)
        q = sigmoid(dense(self.p,self.x,None)[0])
        for n in BITS:
            for multiplier in (.2,2.):
                logits,size,radius,_ = quantized(values,self.p,multiplier*limits(values),n)
                self.assertTrue((np.abs(sigmoid(logits)-q)<=radius+1e-13).all())
                self.assertEqual(size,len(q)*7*((n*5+7)//8))
