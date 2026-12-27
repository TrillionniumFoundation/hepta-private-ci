from itertools import product
from fractions import Fraction as F
from unittest import TestCase
from .attainable import direction,threshold,available,tighten
from ..direct_cancel_online.blend import clip,geometry,objective,CENTERS
from ..direct_cancel_cells.model import LABELS
from ..direct_cancel_suffix.envelope import ceilings,bound,replay


class Test(TestCase):
    def test_weights(self):
        rows = [(F(0),F(0),1),(F(2),F(-1),1),(F(3),F(3),1),
                (F(1),F(2),1),(F(1),F(1,3),1)]
        for h in (F(0),F(1,2),F(1)):
            for side in (-1,1):
                points = direction(rows,h,side)
                H,v = points[-1]
                maximum = side*clip(side*v/H)
                exact = []
                for coins in product((0,1),repeat=len(rows)):
                    W = 1+sum(c*b for (c,g,n),b in zip(rows,coins))
                    y = h+sum(g*b for (c,g,n),b in zip(rows,coins))
                    weight = side*clip(y/W)
                    exact.append(weight)
                    if weight>=side*h:
                        self.assertGreaterEqual(W,threshold(points,weight))
                self.assertEqual(maximum,max(exact))

    def test_envelope(self):
        a,b = (F(1,4),F(3,4),F(0)),(F(3,4),F(0),F(1,4))
        for labels in product(LABELS,repeat=3):
            rows = [(*geometry(a,b,y),j+1) for j,y in enumerate(labels)]
            original = ceilings(rows)
            for h in CENTERS.values():
                simple,sharp,_ = tighten(rows,original,h)
                for p in (F(0),F(1,100)):
                    caps = [bound(rows,t,h,p)["upper"] for t in (original,simple,sharp)]
                    self.assertEqual(caps,sorted(caps,reverse=True))
                    for mask in range(1<<len(rows)):
                        selected = {i for i in range(len(rows)) if mask&(1<<i)}
                        gain,cost = replay(rows,sharp,h,selected)
                        self.assertLessEqual(gain-p*cost,caps[-1])

    def test_both_clipped(self):
        rows = [(F(1),F(-2),1),(F(1),F(4),1)]
        for c,g,C,G in ((F(1),F(-1),F(1),F(1,2)),(F(1),F(2),F(1),F(1,2))):
            _,cap,ends = available(rows,F(1,2),C,G,c,g,4)
            self.assertEqual(ends,[0,1])
            for mask in range(4):
                selected = [rows[i] for i in range(2) if mask&(1<<i)]
                H = 1+sum((v[0] for v in selected),F(0))
                B = F(1,2)+sum((v[1] for v in selected),F(0))
                x,y = clip(B/H),clip((B+g)/(H+c))
                self.assertLessEqual(objective(C,G,x)-objective(C,G,y),cap)
