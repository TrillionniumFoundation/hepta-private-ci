from itertools import product
import unittest

import numpy as np

from prefix_kernel import online,account,starts,SHARE
from prefix_evaluate import ALL,compare


class Prefix(unittest.TestCase):
    def test_latent(self):
        # Sum all hidden paths, for each prefix, without the filter.
        rng = np.random.default_rng(144)
        cases = 0
        for k in (2,3,4):
            for n in range(1,7):
                p = rng.uniform(1.e-5,.72,(n,k))
                y,_ = online(p,np.array([n]))
                _,proof = account(p,np.array([n]),y)
                pred = y.cumprod(axis=0)
                single = once = np.inf
                for t in range(1,n+1):
                    mass = 0.
                    for track in product(range(k),repeat=t):
                        q = 1.
                        jumps = 0
                        for j,i in enumerate(track):
                            jumps += int(j>0 and i!=track[j-1])
                            q *= p[j,i]
                        mass += q/k*(SHARE/k)**jumps*(1-SHARE+SHARE/k)**(t-jumps-1)
                        if t==n and jumps==0:
                            single = min(single,-np.log(q))
                        if t==n and jumps<=1:
                            once = min(once,-np.log(q))
                        cases += 1
                    self.assertAlmostEqual(pred[t-1,2],mass,13)
                    self.assertAlmostEqual(pred[t-1,1],p[:t].prod(axis=0).mean(),13)
                    self.assertAlmostEqual(pred[t-1,0],p[:t].mean(axis=1).prod(),13)
                self.assertAlmostEqual(proof["best"]*n,single,12)
                self.assertAlmostEqual(proof["one"]*n,once,12)
        self.assertEqual(cases,sum((7-i)*k**i for i in range(1,7) for k in (2,3,4)))

    def test_causal(self):
        # Every expert gives a normalized distribution. Replacing only
        # the current byte by each possibility must sum to probability 1.
        rng = np.random.default_rng(97)
        for k in (2,4,7):
            v = rng.dirichlet(np.ones(9),size=(12,k))
            p = v[:,:,0].copy()
            y,_ = online(p,np.array([12]))
            for step in range(12):
                px = []
                for idx in range(9):
                    w = p.copy()
                    w[step] = v[step,:,idx]
                    w[step+1:] = .125
                    changed,_ = online(w,np.array([12]))
                    self.assertTrue(np.array_equal(changed[:step],y[:step]))
                    px.append(changed[step])
                np.testing.assert_allclose(np.sum(px,axis=0),1.,rtol=0.,atol=2.e-15)

    def test_reset(self):
        lens = np.array([1,3,11,1,2,50],dtype=np.uint64)
        p = np.random.default_rng(144).uniform(.0001,.9,(int(lens.sum()),7))
        y,_ = online(p,lens)
        account(p,lens,y)
        for s,n in zip(starts(lens),lens.astype(int),strict=True):
            q,_ = online(p[s:s+n],np.array([n]))
            self.assertTrue(np.array_equal(q,y[s:s+n]))

    def test_recovery(self):
        # A naive normal-domain posterior cannot recover after this switch.
        p = np.repeat([[.99,.01],[.01,.99]],(450,500),axis=0)
        lens = np.array([950])
        y,_ = online(p,lens)
        account(p,lens,y)
        self.assertGreater(y[-1,1],.98)
        self.assertLess(y[460,1],.02)
        self.assertGreater(y[460,2],.97)

    def test_errors(self):
        p = np.full((2,4),.3)
        for bad in ([1],[0,2],[-1,3],[1.,1.]):
            with self.assertRaises(ValueError):
                online(p,np.asarray(bad))
        for v in (0.,1.01,-.1,np.nan,np.inf):
            with self.assertRaises(ValueError):
                online(np.full_like(p,v),np.array([2]))
        y,_ = online(p,np.array([2]))
        for i in (1,2):
            bad = y.copy()
            bad[:,i] /= 8
            with self.assertRaises(ValueError):
                account(p,np.array([2]),bad)

    def test_pairs(self):
        x = np.ones((4,len(ALL)))
        x[:,ALL.index("full_posterior")] = [0.,1.,2.,5.]
        for v in compare(x).values():
            self.assertEqual((v["n"],v["wins"],v["ties"],v["losses"]),(4,1,1,2))
            self.assertEqual(v["deleted"],[-5/3,0.])


if __name__=="__main__":
    unittest.main()
