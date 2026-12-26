from unittest import TestCase

import numpy as np

from ..tree import parts
from .codecs import bounds,contract,encode_decode,escape_decode,escape_encode,share_decode,share_encode


class Codecs(TestCase):
    def setUp(self):
        rng = np.random.default_rng(55)
        self.x = rng.normal(size=(135,320))
        self.x[:,:64] = self.x[:,:64]>0
        self.x[:,64:] /= np.linalg.norm(self.x[:,64:],axis=1,keepdims=True)
        self.w = rng.normal(size=(320,5))

    def test_bound(self):
        contract(self.x)
        top,powers = bounds(self.w)
        _,values = parts(self.x,{"w":self.w})
        self.assertTrue((np.abs(values)<=top[:,None,:]).all())
        for k in range(8):
            for mode in ("escape","coordinate","shared"):
                y,width,tol,worst = encode_decode(values[k],top[k],powers[k],top[k]/10,mode)
                self.assertTrue(np.all(abs(y-values[k])<=tol+1e-12))
                self.assertTrue(np.all(tol<=worst))
                self.assertLessEqual(width.max(),25 if mode=="escape" else 5)
        self.x[1,70] = 4.
        with self.assertRaises(ValueError):
            contract(self.x)
        with self.assertRaises(ValueError):
            contract(self.x+2.)

    def test_escape(self):
        hi = np.ones(5)
        vals = np.array([[1.,-1.,1.00000001,-5.,0.],[1.125,1.,.125,0.,2.],[2.]*5])
        frame = escape_encode(vals,hi)
        self.assertEqual(len(frame),3*5+9*4)
        y = escape_decode(frame,hi,3,hi*5)
        self.assertEqual(y[0,2],1.)
        for bad in (frame[:-1],frame+b'x',frame[:-4]+np.float32(np.nan).tobytes()):
            with self.assertRaises(ValueError):
                escape_decode(bad,hi,3,hi*5)

    def test_shared(self):
        values = np.array([[0.]*5,[8.,-8.,0.,0.,0.],[4.,-4.,2.,1.,-1.],[4.+1e-12,0.,0.,0.,0.]])
        z = share_encode(values,8.)
        self.assertEqual(len(z),20)
        self.assertEqual([t&31 for t in z[::5]],[31,0,1,0])
        y,half = share_decode(z,8.,4)
        self.assertTrue(np.all(np.abs(y-values)<=half))
        for bad in (b'\x00'*5,z[:4],(31+64*32).to_bytes(5,'little')):
            with self.assertRaises(ValueError):
                share_decode(bad,8.,1)
