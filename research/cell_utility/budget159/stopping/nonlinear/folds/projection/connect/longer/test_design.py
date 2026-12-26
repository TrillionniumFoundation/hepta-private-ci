import unittest
import numpy as np
from .design import PAIRS,extend,interactions


class Tests(unittest.TestCase):
    def test_history(self):
        x = np.array([[i,-1] for i in range(7)])
        k = np.array([0,0,0,0,1,2,2])
        self.assertEqual(extend(x,k)[:,-1].tolist(),[0,0,0,1,0,0,0])
        with self.assertRaises(ValueError):
            extend(x,np.arange(7)%3)

    def test_all_pairs(self):
        rng = np.random.default_rng(492)
        w = (1,2,3,4,5)
        x = rng.integers(0,2,(25,(sum(w)+1)*3))
        z = interactions(x,w,PAIRS)
        self.assertEqual(len(PAIRS),105)
        for row,encoded in zip(x,z,strict=True):
            lists = []
            for chunk in row.reshape(3,-1):
                lists.extend(np.flatnonzero(f) for f in np.split(chunk,np.cumsum(w))[:-1])
            pos = len(row)
            for a,b in PAIRS:
                slots = {((i+1)*31+(j+1)*17+7*i*j)%16 for i in lists[a] for j in lists[b]}
                self.assertEqual(set(np.flatnonzero(encoded[pos:pos+16])),slots)
                pos += 16
        with self.assertRaises(ValueError):
            interactions(x,w,[(3,2)])
