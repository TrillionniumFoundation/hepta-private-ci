from unittest import TestCase

import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_line.solver import METHODS as PRIOR,PRIMARY,solve
from ..direct_pcg.solver import partition
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .metric import METHODS,direction,factor,lower,matrix
from .search import rotation


class TestRoots(TestCase):
    def test_diagonal_missing(self):
        a = np.zeros((6,N))
        a[:,0] = 1.
        d = np.arange(N,dtype=float)+5.
        for k in (65,N):
            for rho in (0.,.5,1.):
                p,missing = matrix(a,d,k,rho)
                np.testing.assert_allclose(p,np.diag(d[:k]))
                self.assertEqual(missing,k-1)
            with self.assertRaises(ValueError):
                matrix(a,d,k,1.01)

    def test_solve(self):
        rng = np.random.default_rng(11244)
        a = rng.normal(size=(32,N))
        a[:,64:100] = 0.
        d = np.arange(N,dtype=float)+4.
        g = rng.normal(size=N)
        for k,rho in METHODS.values():
            chol,_,p = factor(a,d,k,rho)
            z = direction(g,d,chol)
            product = z*d
            if k:
                product[:k] = p@z[:k]
            np.testing.assert_allclose(product,-g,atol=1e-10)
            self.assertGreaterEqual(lower(p,d),4.-1e-9)

    def test_rotation(self):
        rng = np.random.default_rng(802331)
        x = np.zeros((40,N-1),np.float32)
        x[:,:64] = rng.integers(0,2,(40,64))
        x[:,64:72] = rng.uniform(-.25,.25,(40,8))
        y = rng.integers(0,2,len(x)).astype(np.float32)
        rows = partition(x,y,np.repeat(np.arange(8),5))
        integer = [prepare(a,b) for a,b in rows]
        center = solve_model(stats(x,y))[0]
        cap = 25270
        models,trace = {},{}
        pair,record,_ = solve(rows,cap,*PRIOR[PRIMARY])
        for i in range(8):
            prior = None if i else (pair[0],pair[1],record)
            row,_ = rotation(rows[i:]+rows[:i],integer[i:]+integer[:i],cap,i,center,models,
                             str(i),trace,prior)
            self.assertEqual(row["spent"],cap)
            self.assertEqual(row["plan"]["rounds"],3)
            self.assertEqual(set(row["variants"]),set(METHODS))
        self.assertEqual(len(models),48)
        self.assertEqual(len(trace),40)
        self.assertTrue(all(s[5]<=s[2] for steps in trace.values() for s in steps))
        row,_ = rotation(rows,integer,13579,0,center,models,"bad",trace)
        self.assertTrue(row["failed"])
