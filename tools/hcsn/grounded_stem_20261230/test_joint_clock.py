import unittest
import numpy as np
from . import joint_clock as c, scale_replay as r


class JointTest(unittest.TestCase):
    def test_marginal(self):
        x=np.array([[.06,.22],[-.18,.24],[.3,-.51],[.42,.02]])
        ref=r.flow(x[None],np.zeros_like(x[None]))[0]
        for m in c.KINDS:
            s=c.initial()
            for row,correct in zip(x,ref,strict=True):
                s,w=c.advance(s,row,.525,m)
                mu,C=c.mean_cov(s)
                np.testing.assert_allclose(mu,correct,rtol=0,atol=1e-14)
                if m=="independent":
                    self.assertAlmostEqual(C[0,1],0,places=13)

    def test_clock(self):
        z=c.initial()
        for rate in [.125,1.82,3.41]:
            v,_=c.advance(z,[.35,.02],.18,"half",rate)
            right,_=c.advance(z,[.35,.02],.18,"half")
            bad,_=c.advance(z,[.35,.02],.18,"half",rate,False)
            np.testing.assert_allclose(v,right,rtol=0,atol=4.e-15)
            self.assertGreater(abs(v-bad).max(),1e-4)
            z=v
        for rate in [np.nan,np.inf,0,-.1]:
            with self.assertRaises(ValueError):
                c.advance(z,[.2,.3],.7,"half",rate)

    def test_extremal(self):
        rng=np.random.default_rng(9703)
        for _ in range(10):
            start=c.initial(rng.dirichlet([1.]*4),rng.random(2))
            schedule=[(rng.random(2)*1.5-.6,rng.uniform(.1,1.),1.) for _ in range(3)]
            joint={k:c.flow(schedule,k,start)[0] for k in c.KINDS}
            for w,best in [((1,-1),"together"),((.5,.5),"opposite")]:
                loss=[c.statistic(v,w)["variance"] for v in joint.values()]
                self.assertAlmostEqual(c.statistic(joint[best],w)["variance"],min(loss))

    def test_shared_initial(self):
        x=[.15,.15]
        v=c.initial([.6,0.,0.,.4])
        same,_=c.advance(v,x,20.,"together")
        self.assertAlmostEqual(c.statistic(same)["variance"],0.,places=12)
        self.assertTrue(abs(same[1])+abs(same[2])<1.e-13)

    def test_semigroup(self):
        for m in c.KINDS:
            x=np.array([-.15,.25])
            s=c.initial()
            a,_=c.advance(s,x,1.,m)
            for _ in range(4):
                s,_=c.advance(s,x,.25,m)
            np.testing.assert_allclose(a,s,atol=1e-14,rtol=0)
            self.assertAlmostEqual(c.statistic(s,copies=10)["variance"],
                                   c.statistic(s)["variance"]/10)

    def test_no_events(self):
        b,events=c.simulated([((.15,.25),0.,1.)],"together",100,1)
        self.assertFalse((b!=.5).any())
        self.assertEqual(events["transitions"],0)
