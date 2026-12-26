from fractions import Fraction
from unittest import TestCase

import numpy as np

from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .certificate import D,M,envelope,exact,prepare
from .solver import METHODS,partition,solve
from .wire import Channel,FORMATS,VALIDATION,decode,vector,width


class Limits(TestCase):
    def test_codec(self):
        x = np.linspace(-1,1,N)
        for kind in FORMATS:
            raw = vector(x,kind)
            self.assertEqual(len(raw),width(kind))
            self.assertLess(max(abs(decode(raw,kind)-x)),.004)
            np.testing.assert_array_equal(decode(vector(np.zeros(N),kind),kind),np.zeros(N))
            with self.assertRaises(ValueError):
                decode(raw[:-1],kind)
        with self.assertRaises(ValueError):
            Channel(VALIDATION,"i8",True)
        with self.assertRaises(ValueError):
            decode(bytes(width("i8")),"i8")

    def test_integer_residual(self):
        minimum = float(np.nextafter(np.float32(0),np.float32(1)))
        a = np.zeros((2,N),np.float32)
        a[:,:3] = [[1.,-.1,minimum],[1.,minimum,.7]]
        y = np.array([1,0])
        x = np.zeros(N,np.float32)
        x[:3] = [.1,-.3,minimum]
        rows = prepare(a,y)
        g = exact(rows,x)
        delta = [sum(Fraction(float(t))*Fraction(float(z)) for t,z in zip(row,x,strict=True))-int(b)
                 for row,b in zip(a,y,strict=True)]
        for j in range(3):
            target = sum(Fraction(float(a[i,j]))*delta[i] for i in range(2))
            self.assertEqual(target,Fraction(g[j],M))
            c,r = envelope(g[j]/M)
            self.assertLessEqual(abs(g[j]-c),r)
        self.assertEqual(minimum,1/D)

    def test_budget(self):
        rng = np.random.default_rng(2412933)
        ids = np.repeat(np.arange(8),3)
        x = np.zeros((len(ids),N-1),np.float32)
        x[:,:7] = rng.normal(size=(len(ids),7))
        y = rng.integers(0,2,len(ids)).astype(np.float32)
        center,_ = solve_model(stats(x,y))
        rows = partition(x,y,ids)
        for kind,diagonal,warm in METHODS.values():
            beta,m,clock = solve(rows,70751,kind,diagonal,warm)
            self.assertEqual(m["rounds"],m["capacity"])
            self.assertEqual(m["iterations"]+int(warm),m["capacity"])
            self.assertEqual(m["spent"],sum(m["charges"].values()))
            self.assertLessEqual(m["spent"],m["cap"])
            self.assertGreaterEqual(clock["total"],clock["validation"]+clock["lift"])
            self.assertLessEqual(np.linalg.norm(beta-center),m["certificate"]["coefficients"]+1e-12)
        empty = partition(x,np.zeros_like(y),ids)
        _,m,_ = solve(empty,70751,"i8",True,False)
        self.assertEqual(m["stop"],"zero")
        self.assertEqual(m["certificate"]["objective"],0.)
