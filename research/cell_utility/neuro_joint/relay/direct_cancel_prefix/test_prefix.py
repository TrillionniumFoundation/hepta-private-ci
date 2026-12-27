import unittest
from itertools import product
from fractions import Fraction as F
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_dual.bound import truth
from ..direct_cancel_pair.outcomes import proposals
from .refuse import assemble
from .path import draw,paths,conditional


def solve(prior,base,m,p):
    arms = proposals(prior,base,m,p)
    return assemble(prior,base,m,p,arms["one"]["policy"],arms["adaptive"]["policy"],arms["adaptive"]["upper"])


class Test(unittest.TestCase):
    def test_strict(self):
        prior = F(1,10),F(1,5),F(7,10)
        plans,net,_ = solve(prior,False,3,F(1,20))
        self.assertGreater(plans["joint"][1],F(5,1000))
        self.assertGreater(plans["joint"][2][0][0],0)
        self.assertLess(net[1],F(-17,1000))
        self.assertLess(plans["refuse"][1],F(-74,1000))
        self.assertFalse(plans["rebid"][0])

    def test_worlds(self):
        for m in range(1,5):
            for base in (True,False):
                prior = (F(3,10),F(0),F(7,10)) if base else (F(1,10),F(1,5),F(7,10))
                for p in (F(0),F(1,20)):
                    plans,net,grid = solve(prior,base,m,p)
                    outside = plans["one"][2][1][:2]
                    results = {k:[] for k in plans}
                    for statuses in product(range(3),repeat=m):
                        y = LABELS[truth(base,tuple(statuses.count(i) for i in range(3)))]
                        for name,arm in plans.items():
                            trace,pred,blocked = draw(prior,arm,outside,m,11,statuses.__getitem__)
                            possible = list(paths(prior,arm,outside,statuses))
                            self.assertEqual(sum(w for w,*_ in possible),1)
                            self.assertIn((len(trace),pred,blocked),[t[1:] for t in possible])
                            costs = sum(w*(loss(q,y)+p*n) for w,n,q,b in possible)
                            results[name].append(loss(prior,y)-costs)
                        offers = list(conditional(plans["joint"],net,grid,statuses))
                        regret = sum(mass*gain for z,j,mass,gain in offers if j<=0)
                        self.assertEqual(results["joint"][-1]-results["refuse"][-1],regret)
                    for name,(buy,floor,*_) in plans.items():
                        self.assertEqual(min(results[name]),floor if buy else 0)
