import unittest

import numpy as np

from . import run as r

c=r.codec


class Exact(unittest.TestCase):
    def test_roundtrip(self):
        for source,fmt in enumerate(c.TYPES):
            xmax=32767 if source else 8*c.w.Q
            values=[0]*(c.w.SIZE if source else c.w.N)
            values[0]=-xmax
            values[-1]=xmax
            a=fmt.pack(*values)
            b=fmt.pack(*values[::-1])
            for mode in range(4):
                prior=None
                for body in (a,a,b,bytes(fmt.size),a):
                    code,payload=c.encode(source,mode,prior,body)
                    self.assertEqual(body,c.restore(source,mode,prior,code,payload))
                    prior=body

    def test_reject(self):
        for raw in (b"\x80"*7,b"\x00\x00",b"\xff\x7f\x01",b"\x00\x80\x00"):
            self.assertRaises(ArithmeticError,c.expand,0,raw)
        who=c.Receiver(1,0,3)
        meta=c.command(1,0,1)
        self.assertRaises(ArithmeticError,who.take,(*meta[:-1],1),b"",1)
        who.take(meta,bytes(c.TYPES[0].size),1)
        for i in (1,3):
            self.assertRaises(ArithmeticError,who.take,c.command(i,0,1),bytes(c.TYPES[0].size),1)

    def test_socket(self):
        route=np.zeros(433,dtype="u1")
        x=np.zeros((433,c.w.N),dtype="<i4")
        x[:,0]=np.arange(len(x))//2
        y,bill,_=r.exchange(1,0,route,x,c.ADAPT)
        np.testing.assert_array_equal(x,y)
        self.assertEqual(bill["tags"][1],216)
