from unittest import TestCase

import numpy as np

from ..teacher_stack.select import head
from .fit import train
from .scoring import inference
from .wire import (BITS,ELEMENTS,INPUT,WIDTH,body,compact,frame,integer_blob,integers,restore)


class Sharding(TestCase):
    def test_moments(self):
        rng = np.random.default_rng(2412919)
        v = np.zeros(ELEMENTS)
        v[::73] = rng.normal(size=len(v[::73]))
        v[-1] = -0.
        simple = compact(v)
        self.assertEqual(restore(simple).tobytes(),v.tobytes())
        for raw in (simple[:-1],simple+bytes(1),simple[:40]):
            with self.assertRaises(ValueError):
                restore(raw)
        broken = bytearray(simple)
        broken[(ELEMENTS-1)//8] |= 128
        with self.assertRaises(ValueError):
            restore(bytes(broken))

    def test_signs(self):
        for width in WIDTH.values():
            top = 1<<(8*width-1)
            x = np.array([-top,-1,0,1,top-1],np.int64)
            data = integer_blob(x,width)
            self.assertEqual(len(data),width*len(x))
            np.testing.assert_array_equal(x,integers(data,len(x),width))
            with self.assertRaises(OverflowError):
                integer_blob(np.array([top],np.int64),width)
            with self.assertRaises(ValueError):
                integers(data[1:],len(x),width)
        f = frame(INPUT,2,3,b"data",12,1)
        self.assertEqual(body(f,INPUT,2,3,12,1),b"data")
        for p in (f[1:],f[:-1],f+bytes(1)):
            with self.assertRaises(ValueError):
                body(p,INPUT,2,3,12,1)
        with self.assertRaises(ValueError):
            body(f,INPUT,2,3,12,2)

    def test_owners(self):
        rng = np.random.default_rng(2412920)
        ids = np.repeat(np.arange(17),7)
        x = np.zeros((len(ids),320),np.float32)
        x[:,:64] = rng.integers(0,2,(len(ids),64))
        x[:,64:] = rng.normal(scale=.02,size=(len(ids),256))
        x[0,64] = -0.
        y = rng.integers(0,2,len(ids)).astype(np.float32)
        raw = np.c_[np.ones(len(x)),x]
        reference = head(raw,y,np.zeros(len(x)),2)
        state,r,_ = train(x,y,ids,[reference])
        self.assertLess(r["merged"],1e-10)
        self.assertLess(r["withdrawal"],1e-10)
        self.assertGreater(r["averaged"],1e-5)
        self.assertEqual(r["bytes"]["dense"],7*(ELEMENTS*8+24))
        for b in BITS:
            result,_ = inference(x,y,ids,state["merged"],np.clip(raw@reference,0,1),b)
            self.assertEqual(result["max_integer_error"],0)
            self.assertEqual(result["distributed"]["partial"],7*(len(ids)*WIDTH[b]+17*20))

    def test_bound(self):
        x = np.zeros((2,320),np.float32)
        x[0,1:64:8] = 1.
        x[0,65] = 1.
        x[1,:64] = 1.
        x[1,65] = -1.
        beta = np.r_[0.,x[0].astype(float)]*7.
        for b in BITS:
            record,_ = inference(x,np.ones(2),np.arange(2),beta,np.ones(2),b)
            self.assertEqual(record["largest_integer"],63*(1<<(2*b)))
