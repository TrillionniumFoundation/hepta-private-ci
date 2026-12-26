from itertools import combinations
import unittest

import numpy as np

from . import fit as f


class FixedWidth(unittest.TestCase):
    def test_cost(self):
        gain=np.zeros((3,4,9),np.int64)
        gain[0,:,1]=[2,2,2,2]
        gain[0,:,2]=[8,1,1,1]
        gain[1,:,1]=[3,0,0,3]
        gain[2,:,1]=[1,1,1,1]
        units=np.full((3,4),9,np.int64)
        for name,expect in zip(f.RULES,([11,6,4],[8,4],[11,4],[11,6,4]),strict=True):
            menu=f.offers(gain,units,name)
            values=[sum(row) for _,_,row in menu]
            self.assertEqual(values,expect)
            for m in range(1,len(menu)+1):
                self.assertEqual(sum(values[:m]),max(sum(u) for u in combinations(values,m)))

    def test_tradeoff(self):
        grid={"common":[["00",2,1,2,3,4],["01",3,3,-1,2,1]],"visible":[[2,1],[5],[2],[3,1]]}
        self.assertEqual(f.gain(grid,"common",1),[1,2,3,4])
        self.assertEqual(f.gain(grid,"visible",1),[2,5,2,3])
