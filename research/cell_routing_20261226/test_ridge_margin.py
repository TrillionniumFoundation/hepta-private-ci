"""No evaluation label is needed for bound, alignment and denominator tests."""
from base64 import b64encode
from copy import deepcopy
from fractions import Fraction
from itertools import product
import os
from pathlib import Path
from random import Random
import unittest

from four_sum import INPUT,Q
from ridge_audit import certify
from ridge_gram import digest
from ridge_margin import Margin,decision
from ridge_overlap import validate
from ridge_refine import compare,unpack


class Threshold(unittest.TestCase):
    def test_all_widths(self):
        for n in range(65):
            for s in range(1,247):
                e = s*(Fraction(1,2)+Fraction(n,1<<23))
                self.assertLess(e+Fraction(1,128),124)
                self.assertLess(Fraction(123)+e,247)

    def test_exact_ties(self):
        d = 1<<26
        for a in range(-5,6):
            q,e = compare([1],d,[[d//2+a]*4],0)
            self.assertEqual((q,e),(int(a>=-2),int(a>=0)))
        self.assertEqual(compare([],1,[],0),(0,0))

    def test_certificates(self):
        d = 1<<18
        t = [[d//2+v for v in (-1,0,5,4)]]
        proof,ref = certify(d,t,[1],12,[-1,0,5,4],1,14)
        self.assertEqual((ref,proof[0:5]),(14,[3,1,1,1,0]))
        with self.assertRaises(ValueError):
            certify(d,t,[1],12,[-1,0,4,4],1,14)

    def test_row_binding(self):
        good = [[0,1],[1,2],[2637,15]]
        validate(good)
        for invalid in ([[False,1]],[[0,True]],[[0,0]],[[3,16]],[[0,1],[0,2]],
                        [[2638,7]],[[5,1],[4,8]],[[-1,1]]):
            with self.assertRaises(ValueError):
                validate(invalid)
        req = dict(requests=dict(script=good))
        replies = [dict(view=i,answer=dict(script=b64encode(bytes([1,0,1])).decode()),
                        request=digest(req)) for i in range(4)]
        gram = [[5]]
        self.assertEqual(unpack(req,replies[::-1],"script",gram,[0]),[[5],[1],[5]])
        for bad in (replies[:3],replies[:3]+[replies[0]],replies*2):
            with self.assertRaises(ValueError):
                unpack(req,bad,"script",gram,[0])
        for key,value in (("request","stale"),("view",False),("answer",dict(script="/wAB")),
                          ("answer",dict(script="AgAB")),("answer",dict(script=""))):
            bad = deepcopy(replies)
            bad[0][key] = value
            with self.assertRaises(ValueError):
                unpack(req,bad,"script",gram,[0])

    @unittest.skipUnless("RIDGE_LIB" in os.environ,"compile ridge_margin.hepta first")
    def test_native_edges(self):
        engine = Margin(Path(os.environ["RIDGE_LIB"]))
        for t in product((-124,-123,-1,0,1,123,124),repeat=4):
            values = [[0]*4 for _ in range(4)]
            for k,v in enumerate(t):
                values[k][k] = v
            result,near,total = decision(engine,values)
            self.assertEqual(total,list(t))
            self.assertEqual(result,sum((v>0)<<j for j,v in enumerate(t)))
            self.assertEqual(near,sum((abs(v)<124)<<j for j,v in enumerate(t)))
        rng = Random(72)
        for j in range(2048):
            raw = INPUT.pack(*(rng.randint(0,2*Q) for i in range(16)))
            engine.checked(raw,40,0)

    @unittest.skipUnless("RIDGE_LIB" in os.environ,"compile ridge_margin.hepta first")
    def test_shapes(self):
        engine = Margin(Path(os.environ["RIDGE_LIB"]))
        raw = INPUT.pack(*([Q]*16))
        for n in range(128):
            self.assertEqual(engine.checked(raw[:n],40,0),(1,b""))
            self.assertEqual(engine.checked(raw+bytes(n+1),40,0),(1,b""))
        for n in range(40):
            self.assertEqual(engine.checked(raw,n,0),(4,b""))
        for i in range(16):
            for v in (2*Q+1,(1<<64)-1):
                words = [Q]*16
                words[i] = v
                self.assertEqual(engine.checked(INPUT.pack(*words),40,0),(2,b""))
