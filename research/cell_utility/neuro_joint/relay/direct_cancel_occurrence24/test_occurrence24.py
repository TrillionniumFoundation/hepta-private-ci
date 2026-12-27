from collections import Counter
from fractions import Fraction as F
from itertools import product
from math import comb
from unittest import TestCase
from .observer import NAMES,LIMIT,encode,decode,value,moments,exchange,width
from .replay import errors


class Test(TestCase):
    def test_exhaustive(self):
        for n in (2,4,8):
            for k in range(1,5):
                trials = list(product(range(n),repeat=k))
                for mode in NAMES:
                    outputs = [sum(value(n,v,mode) for v in Counter(t).values()) for t in trials]
                    avg = F(sum(outputs),len(outputs))
                    if mode in ("full","half","dense"):
                        r = {"full":n,"half":n//2,"dense":1}[mode]
                        m,v = moments(n,r,k)
                        self.assertEqual(avg,m)
                        self.assertEqual(F(sum(x*x for x in outputs),len(outputs))-avg*avg,v)
                    if mode=="full":
                        self.assertEqual(avg,1)
                    if mode=="second":
                        self.assertEqual(avg,1-comb(k-1,2))
                    if mode=="third":
                        self.assertEqual(avg,1+comb(k-1,3))
                    if mode=="cap":
                        e = F(n-1,n)**k
                        p = F(k,n)*F(n-1,n)**(k-1)
                        self.assertEqual(avg,n*(p+(2-n)*(1-e-p)))
        self.assertEqual([moments(32,32,k)[1] for k in (2,3,4)],[31,930,28861])
        self.assertEqual(value(32,2,"full"),-30)

    def test_boundaries(self):
        for v,w in ((0,3),(-2**23,3),(2**23-1,3),(2**23,4),(-2**23-1,4)):
            data = [v]+[0]*8
            self.assertEqual(width(data),w)
            frame = encode(data,8,"full")
            self.assertEqual(decode(frame,8,"full"),data)
            for bad in (b"",frame[1:],frame+b"x",frame[:6]+b"x"+frame[7:]):
                with self.assertRaises(ValueError):
                    decode(bad,8,"full")
            with self.assertRaises(ValueError):
                decode(frame,8,"half")
        raw = [value(32,333,"full")*3320]*9
        self.assertEqual(decode(encode(raw,32,"full"),32,"full"),raw)
        with self.assertRaises(ValueError):
            encode([2**2048]*9,32,"full")

    def test_charges_clip_and_restore(self):
        rows = [[0]*9 for i in range(8)]
        rows[7][0] = 2**23
        rows[7][1] = -10
        table,raw,cost,w = exchange(rows,"full",12)
        self.assertEqual((cost,w),(644+3*9,4))
        self.assertEqual(raw[:2],[2**23,-10])
        self.assertEqual(table["1"],(LIMIT,0,0))
        self.assertEqual(errors([0]*9,raw,table),[2**23+10,LIMIT,2**23-10,LIMIT,1,1])
        rows[3][0] = -(2**23)
        self.assertEqual(exchange(rows,"full",15)[2],644+9)
