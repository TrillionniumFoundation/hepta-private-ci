from unittest import TestCase

import numpy as np

from ..direct_pcg.solver import partition,solve as baseline
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .fit import path
from .solver import METHODS,precondition
from .wire import K,PATH,S,allocation,pack,size,unpack


class TestBlocks(TestCase):
    def test_counts(self):
        rng = np.random.default_rng(9321891)
        for n in (1,2,3,63,64,127,128,255,256,511,512):
            a = rng.integers(0,2,(n,S)).astype(float)
            a[:,0] = 1.
            gram = a.T@a
            raw = pack(gram,n)
            self.assertEqual(len(raw),size(n))
            np.testing.assert_array_equal(unpack(raw,n),gram)
            with self.assertRaises(ValueError):
                unpack(raw[:-1],n)
            with self.assertRaises(ValueError):
                unpack(bytes(size(n)),n)
            if K*n.bit_length()%8:
                with self.assertRaises(ValueError):
                    unpack(raw[:-1]+bytes([raw[-1]|128]),n)
            if n==2:
                with self.assertRaises(ValueError):
                    unpack(bytes([raw[0]|3])+raw[1:],n)
        bad = np.eye(S)
        bad[0,1] = .5
        with self.assertRaises(ValueError):
            pack(bad,1)

    def test_factor(self):
        rng = np.random.default_rng(12998)
        a = rng.integers(0,2,(90,N)).astype(float)
        g = a[:,:S].T@a[:,:S]
        r,d = rng.normal(size=N),(a*a).sum(axis=0)
        for penalty in PATH:
            z = precondition(penalty,(d,),g)(r)
            np.testing.assert_allclose((g+penalty*np.eye(S))@z[:S],r[:S],atol=1e-12)
            np.testing.assert_array_equal(z[S:],r[S:]/(d[S:]+penalty))

    def test_budget_and_reuse(self):
        rng = np.random.default_rng(32717)
        ids = np.repeat(np.arange(8),3)
        x = np.zeros((len(ids),N-1),np.float32)
        x[:,:S-1] = rng.integers(0,2,(len(ids),S-1))
        x[:,S-1:S+7] = rng.normal(size=(len(ids),8))
        y = rng.integers(0,2,len(ids)).astype(np.float32)
        centers = {p:solve_model(stats(x,y),p)[0] for p in PATH}
        rows = partition(x,y,ids)
        for params in METHODS.values():
            kind,block,warm = params
            plan = allocation(rows,100000,*params)
            for mode,field in (("fresh","minimum"),("strict","path_minimum")):
                cap = plan[field]
                under = allocation(rows,cap-1,*params)
                self.assertIsNone(path(rows,under,params,mode,centers))
                exact = allocation(rows,cap,*params)
                _,entries,_,_ = path(rows,exact,params,mode,centers)
                self.assertTrue(all(e[2]==0 for e in entries))
                self.assertEqual(sum(e[0] for e in entries),cap*(3 if mode=="fresh" else 1))
            a,receipts,_,size_a = path(rows,plan,params,"fresh",centers)
            b,other,_,size_b = path(rows,plan,params,"cached",centers)
            self.assertEqual(a.tobytes(),b.tobytes())
            self.assertEqual(size_a,size_b)
            self.assertEqual(sum(u[0]-v[0] for u,v in zip(receipts,other,strict=True)),
                             2*(plan["first"]-plan["again"]))
            if not block:
                old,_,_ = baseline(rows,plan["cap"],kind,True,warm)
                self.assertEqual(old.tobytes(),a[0].tobytes())
