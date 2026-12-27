from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from ..direct_cancel_cells.model import LABELS
from ..direct_cancel_online.blend import CENTERS,clip,geometry,objective
from .envelope import PRICES,ceilings,envelope,replay,first_terms,bound


class Test(TestCase):
    def test_relaxation(self):
        points = [F(i,3) for i in range(4)]
        for p,q in product(points,repeat=2):
            a,b = (p,1-p,F(0)),(q,1-q,F(0))
            for y in LABELS:
                c,g = geometry(a,b,y)
                for C,G in ((F(1),F(-1)),(F(2),F(1,3)),(F(1),F(2))):
                    maximum = envelope(C,G,c,g)
                    for H,u in product((F(1),F(5)),map(F,("-1","0","1/4","1/2","1","2"))):
                        x,z = clip(u),clip((H*u+g)/(H+c))
                        self.assertLessEqual(objective(C,G,x)-objective(C,G,z),maximum)

    def test_all_schedules(self):
        a,b = (F(3,4),F(1,4),F(0)),(F(0),F(1),F(0))
        for labels in product(LABELS,repeat=3):
            rows = [(*geometry(a,b,y),j+1) for j,y in enumerate(labels)]
            terms = ceilings(rows)
            for h in CENTERS.values():
                first = first_terms(rows,terms,h)
                bests = {}
                for mask in range(1<<len(rows)):
                    selected = [i for i in range(len(rows)) if (mask>>i)&1]
                    gain,price = replay(rows,terms,h,selected)
                    if len(selected)==1:
                        self.assertEqual(gain,first[selected[0]])
                    bests[mask] = gain,price
                for p in PRICES:
                    limits = bound(rows,terms,h,p)
                    best = max(gain-p*price for gain,price in bests.values())
                    self.assertLessEqual(limits["single"],best)
                    self.assertLessEqual(best,limits["upper"])
        self.assertEqual(bound([],[],F(0),F(0))["upper"],0)

    def test_visible_limit(self):
        for a,b,y in product(((F(1),F(0),F(0)),(F(0),F(1),F(0))),repeat=3):
            r = sum(v*w for v,w in zip((x-z for x,z in zip(a,b)),(u-z for u,z in zip(y,b))))
            self.assertLessEqual(2*abs(r),4)
