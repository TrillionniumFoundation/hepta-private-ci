import unittest
from fractions import Fraction as F
from itertools import product
from prefix import root
from ..direct_queue.test_queue import mock
from ..direct_queue.replay import calendar,ZERO
from .compare import classify,compare
from .sweep import clocks,partition,replay,reference,MODES


class Cases(unittest.TestCase):
    def test_signs(self):
        r = classify([(0,-1),(1,1),(3,3),(6,0),(7,-1)],7)
        self.assertEqual(r["span"],[[0,-1],[3,1],[6,0],[7,-1]])
        self.assertEqual(r["width"],[1,3,3])
        self.assertEqual((r["least"],r["greatest"]),(-1,3))

    def test_boundary(self):
        for x,y,keyed in product((0,1),repeat=3):
            data = mock([(0,3),(2,8),(3,4),(9,9)],(0,0,y,0))
            data["b"] = mock([(1,4),(4,8),(10,10),(11,11)],(x,0,1,1))["a"]
            dates = calendar(data,ZERO)
            prior = (F(4,5),F(13,20),F(1,10))
            maximum = 12*1000000
            pieces,proof = partition(data,dates,prior,keyed,0,maximum)
            times = clocks(dates)
            edges = {now-e for j,(now,*_) in enumerate(times) for a in times[:j]
                     for e in a[3] if 0<=now-e<=maximum}
            self.assertEqual(proof["candidate_boundaries"],len(edges-{maximum}))
            for end in sorted(edges|{0,maximum}):
                for lag in (end,end+F(1,2)):
                    if lag>maximum:
                        continue
                    _,path,receipts,totals = next(t for t in pieces if t[0]>=lag)
                    self.assertEqual(path,reference(data,times,prior,keyed,0,lag))
                    for q,mode in enumerate(MODES):
                        _,actions,trace,charges = replay(data,times,prior,keyed,0,mode,lag,maximum)
                        self.assertEqual((actions,root(trace),charges),(path,receipts[q],totals[q]))
                        self.assertLessEqual(charges[2],charges[0])
            pair = compare([pieces,pieces],maximum)
            self.assertEqual(pair["segments"],len(pieces))

    def test_toy(self):
        expected = ((4,54),(5,57))
        for z in (0,1):
            data = mock([(0,3),(2,8),(3,4),(9,9)],(0,0,z,0))
            data["b"] = mock([(1,4),(4,8),(10,10),(11,11)],(z,0,1,1))["a"]
            times = clocks(calendar(data,ZERO)[:5])
            prior = (F(4,5),F(13,20),F(1,10))
            for i,mode in enumerate(MODES):
                _,actions,trace,charges = replay(data,times,prior,True,0,mode,0)
                self.assertEqual(actions,(0,0,0,1,1))
                self.assertEqual(charges[:2],expected[z^i if i<2 else 1])
                self.assertEqual(charges[2],4 if i==2 else charges[0])


if __name__=="__main__":
    unittest.main()
