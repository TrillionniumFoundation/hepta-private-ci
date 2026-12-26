import unittest
from collections import Counter

import numpy as np

from fourth_frame import accumulate
from reselect_gate import FLEX
from supplement import (conditional,encode_patch,keys,material,merge,parse,
                        preserved,read_reply,request,size)


class Demand(unittest.TestCase):
    def setUp(self):
        self.d = "airline"
        self.old,_,self.m = material(self.d)
        self.new = self.old[:44]+list(reversed(self.old[44:]))
        self.new[-1] = min(set(FLEX)-set(self.old))
        self.ask = request(self.d,0,2,self.new)

    def test_controls(self):
        for t,peer in ((0,1),(1,2),(2,2)):
            with self.assertRaises(ValueError):
                parse(self.d,t,peer,self.ask)
        with self.assertRaises(ValueError):
            request(self.d,0,2,self.old)
        with self.assertRaises(ValueError):
            merge(Counter(),[1,2],{2:Counter()})
        with self.assertRaises(ValueError):
            merge(Counter(),[1,2],{0:Counter(),2:Counter()})

    def test_exact(self):
        rng = np.random.default_rng(528)
        x = (rng.random((33,109))<.09).astype(np.uint8)
        y = rng.integers(self.m,size=len(x)).tolist()
        for enabled in (0,1):
            x[:,self.new[-1]] = enabled
            a = accumulate(zip(x[:,self.old],y,strict=True))
            b = accumulate(zip(x[:,self.new],y,strict=True))
            n,s = conditional(zip(x[:,self.new],y,strict=True),63)
            marg = Counter({():n,(self.new[-1],):enabled*n})
            raw = encode_patch(self.ask,2,n,s,63,self.m)
            p = read_reply(self.d,0,2,self.ask,raw,marg)
            self.assertEqual(s,p)
            self.assertEqual(merge(preserved(a,self.old,self.new),[2],{2:p}),b)
            for invalid in [raw[:-1],raw+b"x",b"ABCD"+raw[4:]]:
                with self.assertRaises(ValueError):
                    read_reply(self.d,0,2,self.ask,invalid,marg)
            with self.assertRaises(ValueError):
                read_reply(self.d,0,2,self.ask,raw,Counter({():n,(self.new[-1],):1}))

    def test_layout(self):
        for i in (44,52,63):
            self.assertEqual(len(set(keys(i,self.m))),size(self.m))
