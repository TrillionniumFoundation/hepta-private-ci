from unittest import TestCase

import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_pcg.solver import partition
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .solver import METHODS,coefficients,train
from .wire import budget,charge,count,response


class Projected(TestCase):
    def test_budget(self):
        total = 7735
        for j in range(1,31):
            expected = 7*(835+12*j+8*int(j==1))
            self.assertEqual(charge(j),expected)
            total += expected
            self.assertEqual(budget(total)["rounds"],j)
            self.assertEqual(budget(total-1)["rounds"],j-1)
            self.assertEqual(len(response(bytes(count(j)*8),j)),count(j))
            with self.assertRaises(ValueError):
                response(bytes(count(j)*8+1),j)
        self.assertEqual(budget(13720)["spent"],13720)

    def test_singular_system(self):
        t = np.array([[1.,1.,0.],[2.,2.,0.]])
        g = t.T@t
        h = t.T@np.array([2.,1.])
        beta,n = coefficients(g,h)
        self.assertEqual(n,1)
        np.testing.assert_allclose(g@beta,-h,atol=1e-11)
        beta,n = coefficients(np.zeros((2,2)),np.zeros(2))
        self.assertEqual(n,0)
        np.testing.assert_array_equal(beta,np.zeros(2))

    def test_measured_span(self):
        rng = np.random.default_rng(8511644)
        x = np.zeros((64,N-1),np.float32)
        x[:,:64] = rng.integers(0,2,(64,64))
        x[:,64:87] = rng.uniform(-.5,.5,(64,23))
        for y in (rng.integers(0,2,len(x)).astype(np.float32),np.zeros(len(x),np.float32)):
            rows = partition(x,y,np.repeat(np.arange(8),8))
            integer = [prepare(a,b) for a,b in rows]
            center = solve_model(stats(x,y))[0]
            cap = 38500
            for name in METHODS:
                model,record,_ = train(rows,integer,cap,center,name)
                self.assertEqual(len(record["steps"]),5)
                self.assertEqual(sum(record["costs"].values()),budget(cap)["spent"])
                previous = float("inf")
                for k,v in enumerate(record["steps"],1):
                    self.assertLessEqual(v[9],previous+1e-9)
                    previous = v[9]
                    self.assertLessEqual(v[3],v[4])
                    self.assertEqual(v[1],v[4]<0)
                    self.assertLessEqual(v[5],v[2])
                    self.assertLessEqual(v[9],v[10]+1e-9)
                    self.assertLessEqual(v[0],k+1)
                    if not y.any():
                        self.assertFalse(v[1])
                        self.assertEqual(v[0],1)
                self.assertIsNone(train(rows,integer,13719,center,name)[0])
