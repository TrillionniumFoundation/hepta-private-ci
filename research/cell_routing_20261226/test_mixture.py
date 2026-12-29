import unittest

import numpy as np

from mixture_solver import solve,linear_bound,oracle,improve_dual,LIMIT


class Mixture(unittest.TestCase):
    def confirm(self,r,truth):
        self.assertLessEqual(r["lower"],truth+1.e-11)
        self.assertGreaterEqual(r["upper"],truth-1.e-11)
        self.assertAlmostEqual(r["upper"]-r["lower"],r["gap"],12)
        self.assertTrue(r["resolved"])
        self.assertLessEqual(r["evaluations"],LIMIT)
        for v in (r["w"],r["dual"]):
            self.assertAlmostEqual(sum(v),1.,12)
            self.assertGreaterEqual(min(v),0.)

    def test_conflict(self):
        # Two specialist cells, two groups with opposite preferences.
        p = [np.array([[.95,.05]]),np.array([[.05,.95]])]
        base = [-np.log(.95)]*2
        truth = np.log(.95/.5)
        for avg in (False,True):
            self.confirm(solve(p,base,avg),truth)
        for v in p:
            self.confirm(solve([v],base[:1]),0.)

    def test_average_differs(self):
        p = [np.array([[.9,.1]]),np.array([[.4,.6]])]
        self.confirm(solve(p,[0.,0.]),np.log(2.))
        self.confirm(solve(p,[0.,0.],True),-np.log(.9*.4)/2)

    def test_duplicate_experts(self):
        p = [np.full((i,7),.125) for i in range(1,6)]
        self.confirm(solve(p,[0.]*5),np.log(8.))
        self.confirm(solve(p,[1.]*5,True),np.log(8.)-1.)

    def test_grid_enclosure(self):
        rng = np.random.default_rng(71)
        grid = np.array([[i/40,j/40,1-(i+j)/40] for i in range(41) for j in range(41-i)])
        for _ in range(12):
            p = [rng.uniform(.003,.93,(k,3)) for k in (2,4,7)]
            base = np.array([-np.log(x.mean(1)).mean() for x in p])
            r = solve(p,base)
            g = np.stack([-np.log(x@grid.T).mean(0)-b for x,b in zip(p,base,strict=True)])
            self.assertLessEqual(r["lower"],g.max(0).min()+1.e-11)
            self.assertLessEqual(r["upper"],g.max(0).min()+1.e-4)
            self.assertTrue(r["resolved"])

    def test_plane(self):
        rng = np.random.default_rng(25)
        p = [rng.uniform(.01,.98,(k,4)) for k in (2,5,6)]
        for _ in range(8):
            w = rng.dirichlet(np.ones(4))
            f,g,H = oracle(p,w)
            self.assertTrue(np.allclose(g@w,-1.))
            self.assertTrue(np.all(np.linalg.eigvalsh(H)>-1.e-13))
            a = np.array([.2,.3,.5])
            b = improve_dual(f,g,w,a)
            low = linear_bound(f,g,w,b)
            self.assertGreaterEqual(low,linear_bound(f,g,w,a)-1.e-11)
            for v in rng.dirichlet(np.ones(4),size=20):
                vals = [-np.log(x@v).mean() for x in p]
                self.assertGreaterEqual(max(vals),low-1.e-11)

    def test_invalid(self):
        for x in (0.,-1.,np.nan,np.inf,1.000000001):
            with self.assertRaises(ValueError):
                solve([np.array([[.2,x]])],[0.])


if __name__=="__main__":
    unittest.main()
