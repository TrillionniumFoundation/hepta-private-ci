from itertools import product
from unittest import TestCase

from . import fit as f


class Bound(TestCase):
    def test_rounded_prices(self):
        g=f.G
        menu=[{0:[0,0],1:[2*g]*2,2:[5*g]*2},{0:[0,0],1:[4*g]*2,2:[6*g]*2}]
        rates={k:[k*g//2]*2 for k in (0,1,2)}
        cuts=[[g//10,g//25],[g//20,g//20]]
        data=dict(actions=menu,fees=[[g]*2]*2,gates=rates)
        points=[f.b.hull(choice,rates) for choice in menu]
        for m in (1,2):
            prices,charge,bound=f.minimize(data,points,m,cuts)
            best=max(sum(menu[i][z][0] for i,z in enumerate(path))-g
                     for path in product((0,1,2),repeat=m)
                     if f.estimate(data,cuts,path)<=f.LIMIT)
            self.assertGreaterEqual(bound,best)
            self.assertLessEqual(bound,f.upper(data,m,[]))
            self.assertEqual(bound,f.upper(data,m,list(zip(prices,cuts))))
            plan=f.propose(data,points,charge,cuts)
            self.assertLessEqual(f.estimate(data,cuts,plan),f.LIMIT)
