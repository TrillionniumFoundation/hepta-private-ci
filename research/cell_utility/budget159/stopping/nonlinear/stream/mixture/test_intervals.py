from fractions import Fraction as F
from itertools import product
import unittest
import numpy as np

if __package__:
    from .intervals import window, cells, sweep, choose, at, predict, intersection, allowed
else:
    from intervals import window, cells, sweep, choose, at, predict, intersection, allowed


class Sweep(unittest.TestCase):
    def test_ties(self):
        self.assertEqual(window([0,1,-1],[0,-1,1],0),(F(1,2),True,F(1,2),True))
        self.assertIsNone(window([1,0,-1],[-1,0,1],1))
        self.assertEqual(window([0,0],[0,1],1),(0,False,1,True))
        self.assertIsNone(window([0,0],[0,0],1))

    def test_exhaustive_small(self):
        # Enumerate three-label score endpoints and all possible pair crossings.
        for vals in product((-1,0,1), repeat=6):
            a,b = vals[:3],vals[3:]
            spans = [window(a,b,j) for j in range(3)]
            for lo, hi, t in cells((F(1,4),F(1,3),F(1,2),F(2,3),F(3,4))):
                pick = max(range(3),key=lambda i:a[i]*(1-t)+b[i]*t)
                active = []
                for i,w in enumerate(spans):
                    if w is not None:
                        x,l,z,r = w
                        if (x<t or (x==t and l)) and (z>t or (t==z and r)):
                            active.append(i)
                self.assertEqual(active,[pick])

    def test_macro_and_cursor(self):
        rng = np.random.default_rng(233)
        for _ in range(8):
            grids = []
            for size in (3,4):
                a,b = rng.integers(-4, 5, (2,size*7,4), dtype=np.int64)
                y = rng.integers(4,size=size*7)
                tr = np.repeat(np.arange(size),7)
                groups = np.tile([0,0,1,2,2,2,2],size)
                grid,_ = sweep(a,b,y,tr,groups)
                base = a.argmax(axis=1)==y
                for k in range(31):
                    t = F(k,30)
                    delta = (predict(a,b,t)==y).astype(int)-base
                    check = []
                    for j in range(size):
                        knots = [delta[(tr==j)&(groups==g)] for g in range(3)]
                        check.append(sum(F(int(z.sum()),len(z)) for z in knots)/3)
                    self.assertEqual(at(grid,t),tuple(check))
                grids.append(grid)
            q = choose(grids[0])
            self.assertTrue(q==0 or allowed(at(grids[0],q),"dev"))
            answer = intersection(*grids)
            xs = [lo for g in grids for lo,hi in g]
            brute = [(lo,hi) for lo,hi,t in cells(xs)
                     if allowed(at(grids[0],t),"dev") and allowed(at(grids[1],t),"held")]
            self.assertEqual(answer["any"],bool(brute))
            self.assertEqual(F(answer["width"]),sum(h-l for l,h in brute))

    def test_singleton_choice_and_large_denominator(self):
        x = F(1,3)
        dev = {(a,b): (F(0),F(0),F(t==x)) for a,b,t in cells([x])}
        held = {(a,b): (F(0),F(0),F(1),F(0)) for a,b,t in cells([F(1,2)])}
        self.assertEqual(choose(dev),x)
        self.assertEqual(intersection(dev,held),{"any":True,"endpoints":1,"open":0,"width":"0"})
        a = np.array([[5,1]],dtype=np.int64)
        self.assertEqual(predict(a, a[:,::-1], F(10**20,10**20+1)).item(),1)


if __name__ == "__main__":
    unittest.main()
