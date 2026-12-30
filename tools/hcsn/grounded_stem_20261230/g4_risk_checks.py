"""Pre-freeze checks use synthetic drives only. No G4 weights or addresses."""
from fractions import Fraction as F
import unittest
import numpy as np

if __package__:
    from . import g4_risk as g, joint_clock as c
else:
    import g4_risk as g
    from tools.hcsn.grounded_stem_20261230 import joint_clock as c


class Checks(unittest.TestCase):
    def test_vertices_against_exact(self):
        rng = np.random.default_rng(982)
        for h in [(.25,.5,.75), (.25,.5,.75,.25)]:
            trial = g.basis(h)
            for a,q in enumerate(g.hazards(h)):
                masks = g.mc.vertices(tuple(map(F,q)))
                costs = rng.normal(size=(1<<len(h),5))
                reference = np.min([sum(float(r)*costs[m] for m,r in row)
                                    for row in masks],axis=0)
                self.assertTrue(np.allclose((trial.actions[a]@costs).min(axis=0),
                                            reference,atol=1e-12,rtol=0))

    def test_fixed_reduces_to_two(self):
        seq = np.array([[.1,-.4,.3,.7],[-.5,.6,.5,.25],[.8,.25,0.,.4]])
        ds,hs = c.physical(seq)
        for label,base in (("independent","independent"),("aligned_++++","together"),
                           ("aligned_+-++","opposite")):
            tables = [g.fixed_table(label,tuple(h)) for h in hs]
            mean,cov = g.read(g.moments(ds,hs,tables),4)
            pair = [(u[:2],g.DT,1.) for u in seq]
            y,_ = c.flow(pair,base)
            m,w = c.mean_cov(y)
            self.assertLess(np.max(abs(m-mean[:2])),1e-12)
            self.assertLess(np.max(abs(w-cov[:2,:2])),1e-12)

    def test_online_hazards_and_theta(self):
        h = (.3,.45,.52)
        tab = g.online(h,3)
        self.assertLess(g.rate_error(tab,h),1e-12)
        with self.assertRaises(ValueError):
            g.theta_rates(tab,2,g.DT,1.)
        with self.assertRaises(ValueError):
            g.theta_rates(tab,2,.01,0.)
        for speed in (.125,1.,3.1):
            for t in range(g.CELLS):
                now = t*g.WIDTH*speed
                out = g.theta_rates(tab,2,now,speed)
                self.assertLess(np.max(abs(out*speed-tab[t,2])),1e-12)

    def test_prefix_and_stationary(self):
        for h in [(.35,.16,.75),(.55,.41,.25,.1)]:
            seq = [h]*4
            online = g.online_sequence(seq)
            future = g.offline(seq)
            self.assertTrue(all(np.array_equal(a,b) for a,b in zip(online,future)))
            alt = [h,h,h[::-1],h[::-1]]
            past = g.online_sequence(alt)
            self.assertTrue(all(np.array_equal(online[i],past[i]) for i in range(2)))

    def test_coupled_external_paths(self):
        seq = np.array([[.1,-.4,.3],[-.5,.6,.5]])
        ds,hs = c.physical(seq)
        tab = g.online_sequence(hs)
        a,b,k = g.simulate(ds,hs,tab,[1.,1.],1024,1231)
        x,y,k2 = g.simulate(ds,hs,tab,[.4,3.1],1024,1231)
        self.assertTrue(np.array_equal(a,x) and k==k2)
        self.assertLess(np.max(abs(b-y)),1e-12)


if __name__ == "__main__":
    unittest.main(verbosity=2)
