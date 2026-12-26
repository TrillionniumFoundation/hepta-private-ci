from fractions import Fraction as Q
from unittest import TestCase
from . import envelope as e


class Mixtures(TestCase):
    def test_intersection(self):
        data=[(0,0),(1,10)]+[(0,0)]*6
        narrow=e.count(data,(6,7))
        self.assertEqual(narrow[2],(6,7))
        self.assertEqual(narrow[1],(0,0))
        self.assertEqual(narrow[255],(6,7))

    def test_cost(self):
        cost=e.Price(Q(1),Q(1),1,Q(1),Q(1))
        self.assertEqual(cost.deployment(15),cost.deployment(255))
        self.assertEqual(cost.deployment(3)-cost.deployment(15),1)
        stats=dict(given_before=[e.G,2*e.G],given_after=[0,0],given_sent=[3*e.G,4*e.G])
        lo,hi=cost.flow(Q(-1),Q(1),stats)
        self.assertEqual(lo,e.floor((-4-4*Q(193,48))*e.PREC))
        self.assertEqual(hi,e.ceil((-2-3*Q(193,48))*e.PREC))

    def test_tie(self):
        menu=[(-2,4,0,1),(0,0,0,1),(-4,8,0,1),(-4,8,0,1)]
        self.assertEqual(e.hull(menu),dict(points=[["0",1],["1/2",0],["1",2]],between=[1,2]))
        self.assertEqual([e.threshold(x) for x in menu],["1/2",None,"1/2","1/2"])

    def test_unknown(self):
        rows=[[0,2,3],[0,1,2],[0,3,-2]]
        self.assertEqual(e.coefficients(rows,[True,True,False]),[(0,0,0,2),(1,0,1,2),(-2,4,1,2)])

    def test_oracle(self):
        self.assertEqual(e.upper_price(0),0)
        self.assertEqual(e.lower_price(Q(-1,3)),-1)
        # Same first law and prospective gain 4 or -2, so at p=1/4 the best implementable
        # probability of retry is zero. Knowing the direction has value before charging.
        self.assertEqual(e.evaluate((-2,6,0,1),Q(1,4)),Q(-1,2))
        self.assertEqual(e.evaluate((0,4,0,1),Q(1,4)),1)
