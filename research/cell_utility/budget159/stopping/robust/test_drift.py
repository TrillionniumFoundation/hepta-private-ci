import unittest
from itertools import product
from fractions import Fraction as F

from .drift import dominates,extreme,radius,sorted_law,safe
from ...dominance.score import lower_shortfall


class DriftTests(unittest.TestCase):
    def test_all_corners(self):
        for n in range(1,7):
            x = list(range(-2,n-2))
            p = [F(2*(j+1),n*(n+1)) for j in range(n)]
            for t in [*x,F(1,2),7]:
                for g in (1,F(3,2),2,7):
                    ratios = []
                    for w in product((1,g),repeat=n):
                        m = [u*v for u,v in zip(p,w)]
                        ratios.append(sum(u*max(0,t-v) for u,v in zip(m,x))/sum(m))
                    for upper,choose in ((1,max),(0,min)):
                        self.assertEqual(extreme(list(zip(x,p)),t,g,upper),choose(ratios))

    def test_mean_insufficient(self):
        a,b = {0:F(1)},{-1:F(1,8),1:F(7,8)}
        self.assertFalse(dominates(a,b,1))
        self.assertFalse(dominates(b,a,1))
        self.assertIsNone(radius(a,b))

    def test_boundary(self):
        a = {0:F(2,3),1:F(1,3)}
        b = {0:F(1,3),1:F(2,3)}
        self.assertTrue(dominates(a,b,2))
        self.assertFalse(dominates(a,b,2+F(1,2**120)))
        self.assertEqual(radius(a,b),4)
        self.assertEqual(radius(a,a),1)
        for x,y in product([a,b,{-1:F(1)},{3:F(1)}],repeat=2):
            u,v = [dict(payoff=p,mean=sum(k*q for k,q in p.items())) for p in (x,y)]
            self.assertEqual(dominates(x,y,1),lower_shortfall(u,v))

    def test_common_tree(self):
        a = dict(payoff={0:F(1,2),1:F(1,2)},calls=2,mean=F(1,2))
        b = dict(payoff={1:F(1)},calls=1,mean=1)
        self.assertTrue(safe(dict(parent=a,edit=b,parent_cut=a,edit_cut=a),2))
        self.assertFalse(safe(dict(parent=a,edit=a,parent_cut=a,edit_cut=a),2))
        self.assertFalse(safe(dict(parent=a,edit=b,parent_cut=a,edit_cut=a.copy()),2))
