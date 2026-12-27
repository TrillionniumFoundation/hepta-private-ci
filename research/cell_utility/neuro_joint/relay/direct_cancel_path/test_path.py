from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from ..direct_cancel_online.blend import CENTERS,geometry
from ..direct_cancel_cells.model import LABELS
from ..direct_cancel_suffix.envelope import ceilings,bound,replay
from ..direct_cancel_reach.attainable import tighten
from .joint import trial,upper,path,outward,intervals


class Test(TestCase):
    def test_outward(self):
        for a,b in product((F(1,7),F(-1,9)),repeat=2):
            m,q = outward(a,b,F(1,5),F(4,5))
            for p in range(20,81):
                x = F(p,100)
                self.assertGreaterEqual(m*x+q,a*x+b)

    def test_all(self):
        a,b = (F(3,4),F(0),F(1,4)),(F(0),F(3,4),F(1,4))
        for y in product(LABELS,repeat=3):
            rows = [(*geometry(a,b,v),i+1) for i,v in enumerate(y)]
            terms = ceilings(rows)
            for h in CENTERS.values():
                _,sharp,_ = tighten(rows,terms,h)
                choices = [replay(rows,sharp,h,{i for i in range(3) if mask&(1<<i)}) for mask in range(8)]
                dom = intervals(rows,h)
                for price in (F(0),F(1,100)):
                    opt = max(g-price*k for g,k in choices)
                    old = bound(rows,sharp,h,price)
                    sample = trial(rows,sharp,dom,h,price,old["single"],old["upper"])
                    self.assertLessEqual(sample["lower"],opt)
                    self.assertGreaterEqual(sample["upper"],opt)

    def test_clips(self):
        # Large signed innovations cover trajectories with both clipping directions.
        rows = [(F(1,8),F(-2),1),(F(1),F(5),3),(F(1,8),F(-2),1),(F(0),F(0),1)]
        for h in CENTERS.values():
            dom = intervals(rows,h)
            p = F(1,100)
            terms = ceilings(rows)
            hi,slopes = upper(rows,dom,h,p,[h]*4)
            states,gain,subset = path(rows,terms,h,p,slopes)
            gross,cost = replay(rows,terms,h,subset)
            self.assertEqual(gross-p*cost,gain)
            for mask in range(16):
                x,n = replay(rows,terms,h,{i for i in range(4) if mask&(1<<i)})
                self.assertLessEqual(x-p*n,hi)
