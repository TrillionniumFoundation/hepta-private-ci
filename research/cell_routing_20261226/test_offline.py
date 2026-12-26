from collections import Counter
import unittest

import numpy as np

from offline import decode_sum, encode_sum, stamp
from reselect_gate import FLEX
from supplement import conditional, material


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.d = "airline"
        self.t = 0
        self.members = {1:b"a"*32,2:b"b"*32}
        self.new = material(self.d)[0].copy()
        self.new[47] = min(set(FLEX)-set(self.new))
        x = np.zeros((4,64),dtype=np.uint8)
        x[:3,47] = 1
        x[0,2] = x[1,12] = 1
        n,self.counts = conditional(zip(x,[1,2,4,2],strict=True),47)
        self.side = Counter({():n,(self.new[47],):3})
        self.raw = encode_sum(self.d,self.t,self.new,self.members,self.side,self.counts)

    def test_state(self):
        h = decode_sum(self.d,self.t,self.new,self.members,self.side,self.raw)
        self.assertEqual(h,self.counts)
        self.assertEqual(h[47,],3)
        for v in [self.raw[:-1],self.raw+b"x",b"TEST"+self.raw[4:]]:
            with self.assertRaises(ValueError):
                decode_sum(self.d,self.t,self.new,self.members,self.side,v)

    def test_bindings(self):
        altered = {**self.members,2:b"z"*32}
        other = {0:b"a"*32,2:b"b"*32}
        for t,v in [(1,other),(1,self.members),(0,altered)]:
            with self.assertRaises(ValueError):
                decode_sum(self.d,t,self.new,v,self.side,self.raw)
        with self.assertRaises(ValueError):
            stamp(self.d,0,self.new,{i:b"z"*32 for i in range(3)})
        cols = self.new[:]
        cols[45],cols[48] = cols[48],cols[45]
        with self.assertRaises(ValueError):
            decode_sum(self.d,0,cols,self.members,self.side,self.raw)
