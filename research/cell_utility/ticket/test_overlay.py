import unittest
import numpy as np
from .overlay import constraints,solve,evaluate


class TraceGate(unittest.TestCase):
    def test_exhaustive_vs_sweep(self):
        rng = np.random.default_rng(197)
        for n in (2,9,240):
            for _ in range(27):
                y = rng.choice([0,1,7,8,9],size=n*2,p=[.7,.1,.1,.05,.05])
                p = rng.integers(2,size=n*2)
                data = (y,p,np.arange(0,len(y)+1,2))
                q = rng.integers(-2,3,size=(n*2,3))
                c = constraints(data,q)
                best = solve(c)
                candidates = []
                for t in [-np.inf,*np.unique(q.max(axis=1))]:
                    x = np.where(q.max(axis=1)>t,q.argmax(axis=1)+7,p)
                    ok = (x==y).reshape(-1,2).all(1)
                    old = (y<7).reshape(-1,2).all(1)
                    loss = ((y==p).reshape(-1,2).all(1)&~ok).sum()
                    if 100*loss<=old.sum():
                        candidates.append((int(ok.sum()),int(ok[~old].sum()),t))
                count,mixed,t = max(candidates)
                self.assertEqual((count,mixed),(best["total"],best["mixed"]))
                self.assertEqual(max(x[1] for x in candidates),best["maximum_mixed"])
                self.assertEqual("-inf" if t==-np.inf else t,best["cut"])
                self.assertEqual(evaluate(data,c,best["cut"])["all"]["complete"],count)

    def test_conflict(self):
        data = (np.array([0,7]),np.array([0,0]),np.array([0,2]))
        c = constraints(data,np.array([[2,1,0],[2,1,0]]))
        d = evaluate(data,c,1)
        self.assertEqual(d["feasible"]["impossible"],1)
        self.assertEqual(solve(c)["total"],0)
