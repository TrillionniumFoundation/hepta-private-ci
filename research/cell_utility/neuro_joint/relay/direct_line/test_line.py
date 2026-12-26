from unittest import TestCase

import numpy as np

from ..direct_pcg.certificate import D,M,exact,lift,prepare as baseline
from ..direct_pcg.solver import partition
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .dyadic import U,prepare,product,upward
from .fit import panel
from .solver import METHODS,PRIMARY,decide,solve
from .wire import Ledger,enclosure,gradient,nearest,value,vector,width,wire_plan


def sample():
    rng = np.random.default_rng(2212401)
    x = np.zeros((48,N-1),np.float32)
    x[:,:64] = rng.integers(0,2,(48,64))
    x[:,64:80] = rng.uniform(-.5,.5,(48,16))
    y = rng.integers(0,2,len(x)).astype(np.float32)
    return x,y,np.repeat(np.arange(8),6)


class TestLine(TestCase):
    def test_codes_and_enclosures(self):
        for bits in (8,4):
            for x in (np.zeros(N),np.linspace(-1.,1.,N),np.full(N,1./D)):
                coded = vector(x,bits)
                self.assertEqual(len(coded),width(bits))
                decoded = value(coded,bits)
                self.assertLessEqual(np.max(abs(decoded-x)),.126)
                if bits==4:
                    with self.assertRaises(ValueError):
                        value(coded[:-1]+bytes([16]),bits)
                with self.assertRaises(ValueError):
                    value(coded[:18]+bytes([1<<(bits-1)])+coded[19:],bits)
                with self.assertRaises(ValueError):
                    value(coded[:-1],bits)
                g = [round(z*M) for z in x]
                c,r = enclosure(gradient(g,bits),bits)
                self.assertTrue(all(abs(i-j)<=k for i,j,k in zip(g,c,r,strict=True)))
        for shift in range(7):
            for v in range(-700,701):
                self.assertEqual(nearest(v,shift),round(v/(1<<shift)))

    def test_exact(self):
        x,y,_ = sample()
        x[1,0] = np.nextafter(np.float32(0),np.float32(1))
        a = np.c_[np.ones(len(x)),x]
        weights = np.linspace(-.25,.25,N,dtype=np.float32)
        weights[1] = x[1,0]
        data = prepare(a,y)
        r = data.residual(weights)
        g = data.gradient(r)
        self.assertEqual(g,exact(baseline(a,y),weights))
        direct = [sum(lift(v,D)*lift(w,D) for v,w in zip(row,weights,strict=True))
                  -int(label)*D*D for row,label in zip(a,y,strict=True)]
        self.assertEqual(sum(z*z for z in direct),product(r,r))
        for n in (0,1,-1,U-1,-U+1,4*U+1,-4*U-1):
            self.assertGreaterEqual(lift(upward(n),U),n)

    def test_rounded_rejection(self):
        a = np.zeros((1,N))
        a[0,0] = 1.
        data = [prepare(a,np.zeros(1))]*8
        for step,expected in ((0.,False),(2.,False),(-1.,True)):
            local = [np.ones(N,"<f4") for _ in range(8)]
            link = Ledger(wire_plan(8,8,True,20000))
            accepted,actual,upper = decide(data,local,link,local.copy(),[U]*8,step,1)
            self.assertEqual(accepted,expected)
            self.assertEqual(actual,upper)
            self.assertEqual(expected,actual<0)
            np.testing.assert_array_equal(local[0],np.full(N,int(not expected)))

    def test_caps(self):
        x,y,ids = sample()
        rows = partition(x,y,ids)
        center = solve_model(stats(x,y))[0]
        models = {}
        record,_ = panel(rows,18000,center,0,models,"demo")
        for name,params in METHODS.items():
            v = record["variants"][name]
            self.assertLessEqual(v["spent"],18000)
            self.assertGreater(len(v["steps"]),0)
            for entry in v["steps"]:
                self.assertLessEqual(entry[3],entry[4])
                self.assertEqual(entry[1],entry[4]<0)
                self.assertLessEqual(entry[5],entry[2])
            minimum = v["plan"]["setup"]+v["plan"]["step"]
            self.assertIsNone(solve(rows,minimum-1,*params)[0])
        self.assertEqual(record["variants"][PRIMARY]["spent"],13580)
        zero = partition(x,np.zeros_like(y),ids)
        _,v,_ = solve(zero,13580,*METHODS[PRIMARY])
        self.assertFalse(v["steps"][0][1])
        self.assertEqual(v["steps"][0][-2],0.)
