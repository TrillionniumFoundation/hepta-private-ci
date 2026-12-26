from unittest import TestCase

import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_line.solver import initial
from ..direct_line.wire import gradient,wire_plan
from ..direct_pcg.certificate import D,M
from ..direct_pcg.solver import partition
from ..direct_secant.observe import Recorded
from ..direct_secant.search import solve as before
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .difference import METHODS,metric,normalized,secant
from .search import rotation


class GradientDifference(TestCase):
    def test_sign(self):
        v = [M]+[0]*(N-1)
        d = np.full(N,4.)
        for dot,radius in ((-1,0),(0,0),(D*M,D*M)):
            w,count = normalized((v,v,dot,radius),d,False,2,1)
            self.assertFalse(w.any())
            self.assertEqual(count,0)
        w,count = normalized((v,v,D*M+1,D*M),d,False,2,1)
        self.assertEqual(w[0],1.)
        self.assertEqual(count,0)

    def test_integer(self):
        rng = np.random.default_rng(107311)
        for _ in range(8):
            first = [int(x)*(M>>12) for x in rng.integers(-500,500,N)]
            last = [int(x)*(M>>12) for x in rng.integers(-500,500,N)]
            diff = [int(x)*(D>>12) for x in rng.integers(-500,500,N)]
            c,r,dot,radius = secant(diff,gradient(first,8),gradient(last,8))
            exact = sum(s*(v-u) for s,u,v in zip(diff,first,last,strict=True))
            self.assertLessEqual(abs(dot-exact),radius)
        with self.assertRaises(ValueError):
            metric(None,[],None,[],3,"last_delta",(1,None,[]))
        with self.assertRaises(ValueError):
            metric(None,[],None,[],3,"anchor_delta",(2,None,[]))
        with self.assertRaises(ValueError):
            metric(None,[],None,[],3,"anchor_delta",None)

    def test_control(self):
        rng = np.random.default_rng(263018)
        x = np.zeros((48,N-1),"<f4")
        x[:,:64] = rng.integers(0,2,(len(x),64))
        x[:,64:72] = rng.uniform(-.25,.25,(len(x),8))
        y = rng.integers(0,2,len(x)).astype("<f4")
        rows = partition(x,y,np.repeat(np.arange(8),6))
        center = solve_model(stats(x,y))[0]
        integer = [prepare(a,v) for a,v in rows]
        for rounds in (1,3):
            cap = 7735+5845*rounds
            source = Recorded(wire_plan(8,8,True,cap))
            start,d = initial(rows,source,8,True)
            beta,bill,trace,details,_,_ = before(rows,integer,source,start,d,center,"secant")
            frozen = dict(plan=source.plan,variants={"secant":details},**bill)
            old = dict(arm_anchor=start[0],arm_secant=beta)
            observation = {}
            result,_ = rotation(rows,integer,cap,0,center,{},"arm",{},frozen,old,
                                {"arm_secant":trace},observation)
            self.assertEqual(set(result["variants"]),set(METHODS))
            for v in observation.values():
                self.assertEqual(len(v),7*(rounds-1))
