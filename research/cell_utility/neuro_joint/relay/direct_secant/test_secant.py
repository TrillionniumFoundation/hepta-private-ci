from unittest import TestCase

import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_line.solver import initial
from ..direct_line.wire import GRAD,gradient,wire_plan
from ..direct_pcg.certificate import M
from ..direct_pcg.solver import partition
from ..direct_roots.search import rotation as baseline
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .observe import METHODS,Observation,Recorded,estimate
from .search import rotation


class Secant(TestCase):
    def test_charges(self):
        link = Recorded(wire_plan(8,8,True,20000))
        packet = gradient([0]*N,8)
        for i in range(1,7):
            link.transfer(GRAD,i,packet,1)
        with self.assertRaises(ValueError):
            link.current(1)
        link.transfer(GRAD,7,packet,2)
        with self.assertRaises(ValueError):
            link.current(1)

    def test_projection(self):
        x = np.zeros(N)
        x[0] = 1.
        owner = Observation(.5,np.zeros(N),np.ones(N))
        pos = gradient([M,3*M]+[0]*(N-2),8)
        w,g,s,y,c,n = estimate(owner,x,pos,1,1,"secant")
        self.assertEqual((c,n),(1.,1))
        self.assertEqual(w[:2].tolist(),[1.,1.])
        ctrl = estimate(owner,x,pos,1,1,"sign_flip")[0]
        self.assertTrue(np.array_equal(abs(w),abs(ctrl)))
        neg = gradient([-M,3*M]+[0]*(N-2),8)
        self.assertFalse(estimate(owner,x,neg,1,1,"secant")[0].any())
        self.assertFalse(estimate(owner,x,gradient([0]*N,8),1,1,"secant")[0].any())

    def test_penalty(self):
        # One-dimensional exact local ridge solution: G=1, lambda=1, beta=1/2, target=1.
        # At x=1 the residual gradient vanishes, but curvature is positive.
        x = np.zeros(N)
        x[0] = 1.
        o = Observation(1.,x/2,x)
        z = gradient([0]*N,8)
        self.assertEqual(estimate(o,x,z,1,1,"secant")[0][0],1.)
        self.assertEqual(estimate(o,x,z,1,1,"omit_ridge")[0][0],0.)

    def test_reproduction(self):
        rng = np.random.default_rng(180319)
        x = np.zeros((48,N-1),"<f4")
        x[:,:64] = rng.integers(0,2,(len(x),64))
        x[:,64:72] = rng.uniform(-.25,.25,(len(x),8))
        y = rng.integers(0,2,len(x)).astype("<f4")
        rows = partition(x,y,np.repeat(np.arange(8),6))
        center = solve_model(stats(x,y))[0]
        integer = [prepare(a,v) for a,v in rows]
        cap = 19425
        prior,expected = {},{}
        frozen,_ = baseline(rows,integer,cap,0,center,prior,"arm",expected)
        models,steps,observed = {},{},{}
        result,_ = rotation(rows,integer,cap,0,center,models,"arm",steps,
                            frozen,prior,expected,observed)
        self.assertEqual(result["spent"],cap)
        self.assertEqual(set(result["variants"]),set(METHODS))
        self.assertEqual(len(observed),3)
        for key,terms in observed.items():
            self.assertEqual(len(terms),2)
            self.assertEqual(len(terms[0]),7)
            for v in steps[key]:
                self.assertLessEqual(v[5],v[2])
