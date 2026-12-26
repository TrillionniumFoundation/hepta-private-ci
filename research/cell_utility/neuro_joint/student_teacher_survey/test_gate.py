from fractions import Fraction as Q
from unittest import TestCase
from . import gate as g

class Gating(TestCase):
    def test_slack(self):
        for n in (*g.N,5,10**6):
            for w in (1,77,10**15):
                s=g.slack(w,n)
                self.assertLess(2*(s-1)**2,w*w*n*7)
                self.assertGreaterEqual(2*s*s,w*w*n*7)

    def test_costs(self):
        policy={75:Q(1,10**5),90:Q(1,10**4)}
        groups=[(Q(i),Q(i),Q(i)) for i in (0,1)]
        for n in g.N:
            z=g.cuts(n,256,0,groups,[0,1],policy,Q(1,1000))
            for k in (75,90):
                want=g.ceil(Q(n*k,100))+g.slack(1,n)
                self.assertEqual(z[k],want if want<=n else g.OFF)
        blocked=g.cuts(4096,64,0,groups,[0,1],policy,Q(1,1))
        self.assertEqual(list(blocked.values()),[g.OFF,g.OFF])

    def test_vertex(self):
        a=(Q(1,4),Q(3,4))
        b=(Q(0),Q(1,2))
        self.assertEqual(g.robust(3,-1,a,b),Q(-1,2))
        self.assertEqual(g.robust(-3,7,a,b),Q(-9,4))
        self.assertEqual(g.robust(3,7,a,b),Q(3,4))

    def test_bounds(self):
        n=4096
        for cut in (2500,0,n):
            p=g.probability(n,[0,1],(Q(1,2),Q(1,2),Q(1,4)),cut)
            if cut:
                self.assertLessEqual(p[1],Q(1,1024))
            else:
                self.assertEqual(p[0],1)
        self.assertEqual(g.probability(n,[0,1],(Q(1),Q(1),Q(0)),n),(1,1))
