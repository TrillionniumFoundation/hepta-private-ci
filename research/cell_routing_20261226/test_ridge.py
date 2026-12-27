"""Exact arithmetic, withdrawal, placement, packed Gram and boundary tests."""
from copy import deepcopy
from fractions import Fraction
from random import Random
import unittest

import numpy as np

from four_input import CONTROL,packets
from native_life import Q
from ridge_gram import VIEWS,recover,send
from ridge_peer import payload,projection
from ridge_solve import SCALE,WINDOWS,bridge,exact,labels,nearest,solve


class Dual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = packets(CONTROL)
        cls.rows = [send(p) for p in cls.p]
        cls.train = cls.p[0]["train"]
        cls.k = recover(cls.rows,cls.train)
        cls.message,cls.report = bridge(cls.rows,cls.train,WINDOWS[0])

    def test_empty_and_repeated_rows(self):
        self.assertEqual(exact([],[]),(1,[]))
        empty = {"free":[[0,0]]*64}
        self.assertEqual(solve(self.k,empty,"free"),([],([],1,[])))
        train = {"free":[[1,0]]*64}
        q,(ids,d,v) = solve([[3]*64 for _ in range(64)],train,"free")
        self.assertEqual(d,196*4**63)
        self.assertEqual(v,[[4**63,0,0,0]]*64)
        self.assertEqual(q,[[round(Fraction(SCALE,196)),0,0,0]]*64)
        self.assertEqual(len(ids),64)

    def test_numerators(self):
        rng = np.random.default_rng(7002)
        for n in [1,3,6,15,32,64]:
            x = rng.integers(0,2,(n,30))
            a = x@x.T+4*np.eye(n,dtype=np.int64)
            b = rng.integers(0,2,(n,4))
            d,t = exact(a.tolist(),b.tolist())
            actual = np.array([[v/d for v in row] for row in t])
            np.testing.assert_allclose(np.linalg.solve(a,b),actual,rtol=0,atol=1e-12)

    def test_rounding(self):
        for den in (2,6,32,1<<22):
            for r in range(-10,11):
                for offset in (-1,0,1):
                    t = den*r+den//2+offset
                    self.assertEqual(nearest(t,den),round(Fraction(t,den)))
        for j in VIEWS:
            for r in range(-4,5):
                w = projection(dict(view=j,alpha=[(2*r+1)<<21],words=[3]))
                self.assertEqual(w[1],round(r+.5))
                self.assertEqual(w[-1],0 if j else round(r+.5)-(1<<17))
                self.assertLess(sum(map(abs,w)),Q)

    def test_bad_system(self):
        for a in ([[1,1],[1,1]],[[1,-2],[-2,1]],[[1,2],[1,4]]):
            with self.assertRaises(ValueError):
                exact(a,[[0]*4]*2)
        with self.assertRaises(ValueError):
            nearest(0,False)
        with self.assertRaises(ValueError):
            exact([[1]],[[1,0,True,1]])

    def test_sort_and_dimensions(self):
        for j in VIEWS:
            a = deepcopy(self.rows)
            Random(j).shuffle(a)
            self.assertEqual(recover(a,self.train),self.k)
        self.assertEqual(self.k[0][1],1+sum(((p["words"][0]&p["words"][1])>>1).bit_count()
                                           for p in self.p))
        self.assertEqual(len(labels(self.train,"single")),43)
        self.assertEqual([self.report["solve"][k]["n"] for k in WINDOWS[0]],[64,43])

    def test_training_only(self):
        for j,p in enumerate(self.p):
            z = deepcopy(p)
            z["words"][64:] = [1]*78
            self.assertEqual(send(z),self.rows[j])
            w = 1+len(range(j,245,4))
            for x in (0,-1,3+(1<<w),False,2):
                z["words"][0] = x
                with self.assertRaises(ValueError):
                    send(z)

    def test_bad_messages(self):
        for k,v in (("view",2),("view",False),("schema","old"),("labels","0"*64),
                    ("source","g"*64),("gram","/w"+"A"*2772),("gram","/"+self.rows[0]["gram"][1:])):
            rows = deepcopy(self.rows)
            rows[0][k] = v
            with self.assertRaises(ValueError):
                recover(rows,self.train)
        dropped = deepcopy(self.train)
        dropped["single"][0] = [1,0]
        with self.assertRaises(ValueError):
            labels(dropped,"single")
        for value in (2*SCALE+1,False,3.5):
            b = deepcopy(self.message)
            b["updates"]["script"][3][2] = value
            with self.assertRaises(ValueError):
                payload(self.p[1],"script",2,b)

    def test_all_shards(self):
        for m in WINDOWS[0]:
            for u in VIEWS:
                for j,p in enumerate(self.p):
                    data = payload(p,m,u,self.message)
                    w = projection(data)
                    self.assertEqual(w[0],0)
                    self.assertFalse(any(w[1+len(range(j,245,4)):64]))
                    if j:
                        self.assertEqual(w[-1],0)
