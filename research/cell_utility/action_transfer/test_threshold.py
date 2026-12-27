import unittest
from itertools import product
import numpy as np
from .threshold import best,box


class Boxes(unittest.TestCase):
    def test_ties(self):
        y = np.array([0,2,0])
        b = box(y,np.array([1,2,1]),np.array([0,0,1]),np.array([1.,1.,0.]))
        self.assertEqual(best([b])[0],0)
        self.assertIsNone(box(y,np.ones(3),np.array([0,0,1]),np.ones(3)))
        self.assertEqual(best([((0,1),(0,1)),((1,2),(0,1))])[0],1)

    def test_independent(self):
        rng = np.random.default_rng(731)
        grid = [-np.inf,-1,0,1,np.inf]
        for _ in range(70):
            arr = rng.choice(grid,size=(25,2,2))
            boxes = [tuple((min(r),max(r)) for r in b) for b in arr]
            count = lambda x,y: sum(l<=x<h and i<=y<j for (l,h),(i,j) in boxes)
            opt,chosen = best(boxes)
            self.assertEqual(opt,max(count(a,b) for a,b in product(grid,repeat=2)))
            self.assertEqual(opt,count(*chosen))
