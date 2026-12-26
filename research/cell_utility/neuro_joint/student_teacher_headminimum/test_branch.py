import unittest
from collections import Counter

from . import branch as g


class Branches(unittest.TestCase):
    def sample(self):
        z=(0,)*85
        x=(1,)+(0,)*84
        y=(0,1)+(0,)*83
        keys=[((0,(z,x,y)),([0,1,1],[0,0,0],[0,0,0]))]
        # Trivial 0>=0 placeholder. A genuine comparison is added by a branch.
        matrix=g.np.zeros((1,86),dtype=g.np.int64)
        return keys,g.options(keys),matrix

    def test_split(self):
        mask,tree=g.covering(*self.sample(),0,Counter())
        self.assertEqual(mask,3)
        self.assertEqual(tree[0],0)
        self.assertEqual(len(tree[1]),2)

    def test_found(self):
        mask,w=g.covering(*self.sample(),2,Counter())
        self.assertIsNone(mask)
        self.assertGreater(w[1],0)
