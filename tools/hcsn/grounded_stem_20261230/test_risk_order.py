import itertools
import math
import unittest

import numpy as np

if __package__:
    from . import risk_order as r
else:
    import risk_order as r


class RiskOrder(unittest.TestCase):
    def test_generator_sign(self):
        # A test function with mixed bit difference 7-2-3+1 = 3.
        values=np.array([1.,2.,3.,7.])
        for s in range(4):
            q1,q2=.33,.71
            def generator(g):
                return ((q1-g)*(values[s^2]-values[s])+(q2-g)*(values[s^1]-values[s])+
                        g*(values[s^3]-values[s]))
            same=q1*r.SAME[s]
            opposite=q1*r.OPPOSITE[s]
            for g in (0.,.09,.25,q1):
                self.assertAlmostEqual(generator(g)-generator(0),3*g*(1 if same else -1))
                self.assertLessEqual(generator(g),generator(same)+1e-15)
                self.assertGreaterEqual(generator(g),generator(opposite)-1e-15)

    def test_reset_event_construction(self):
        # Each target bit has a common stream plus the residual of its own rate.
        up=[.5,.34]
        down=[.23,.6]
        for mode in (r.SAME,r.OPPOSITE):
            common=[]
            for x in range(2):
                y=x if mode==r.SAME else 1-x
                u=(down,up)[x][0]
                v=(down,up)[y][1]
                common.extend([(x,y,min(u,v)),(x,None,max(u-v,0.)),(None,y,max(v-u,0.))])
            for a,b in itertools.product(range(2),repeat=2):
                row=np.zeros(4)
                for c,d,rate in common:
                    row[(a if c is None else c)*2+(b if d is None else d)]+=rate
                s=2*a+b
                h1=(up,down)[a][0]
                h2=(up,down)[b][1]
                self.assertAlmostEqual(row[s^3],mode[s]*min(h1,h2))
                self.assertAlmostEqual(row[s^3]+row[s^2],h1)
                self.assertAlmostEqual(row[s^3]+row[s^1],h2)

    def test_ranking(self):
        a, b=r.ranking(512), r.ranking()
        self.assertGreater(a["fixed_mean_difference"],0)
        self.assertLess(a["same_success"],a["opposite_no_flip"])
        self.assertGreater(b["opposite_success_interval"][0],a["opposite_success_interval"][0])
        self.assertLess(b["opposite_success_interval"][1],a["opposite_success_interval"][1])
        self.assertLess(a["same_success"],b["opposite_success_interval"][0])

    def test_stopped_variance_quadrature(self):
        x,w=np.polynomial.legendre.leggauss(48)
        t,w=r.T*(1+x)/2, r.T*w/2
        for rate in (.5,1.):
            # Survival atom at T plus the pre-T density.
            y=r.AMP*(1-np.exp(-r.K*t))
            end=r.AMP*(1-math.exp(-r.K*r.T))
            m=[float((w*rate*np.exp(-rate*t)) @ (y**i)+math.exp(-rate*r.T)*end**i) for i in (1,2)]
            exact=r.stopped(rate,r.AMP)
            self.assertAlmostEqual(exact["mean"],m[0],places=14)
            self.assertAlmostEqual(exact["variance"],m[1]-m[0]**2,places=14)

    def test_different_clocks(self):
        out=r.clocks(32)
        self.assertEqual(out["policies"],81)
        self.assertLess(out["same"]["var_diff"],out["independent_jumps"]["var_diff"])
        self.assertLess(out["opposite"]["var_sum"],out["independent_jumps"]["var_sum"])
        self.assertGreater(out["independent_jumps"]["covariance"],0)

    def test_adaptive_decision(self):
        obj=r.bellman(32)
        for loss in ("quadratic","hinge"):
            self.assertAlmostEqual(obj[loss]["same"],obj[loss]["adaptive_min"])
            self.assertAlmostEqual(obj[loss]["opposite"],obj[loss]["adaptive_max"])
        clf=obj["classification_error"]
        self.assertLess(clf["adaptive_min"],clf["opposite"])
        self.assertLess(clf["opposite"],clf["same"])


if __name__=="__main__":
    unittest.main()
