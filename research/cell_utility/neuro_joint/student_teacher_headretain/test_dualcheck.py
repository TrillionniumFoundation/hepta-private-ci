import unittest

import numpy as np

from . import dualcheck as sc


class Mutual(unittest.TestCase):
    def test_exhaustive(self):
        rng=np.random.default_rng(11)
        for _ in range(70):
            masks=rng.integers(1,256,size=15).tolist()
            answers=[j.bit_count() for j in range(256) if not (j&(j>>1)&85)
                     and all(j&k for k in masks)]
            if answers:
                self.assertTrue(sc.exists(masks,min(answers))[0])
            self.assertFalse(sc.exists(masks,min(answers,default=5)-1)[0])

    def test_cut(self):
        a=np.array([[1,-1],[-1,2]])
        h=np.array([1,1])
        q=np.array([[0,1],[2,2]])
        self.assertEqual(sc.cuts([[0,1],[1,1]],a,h,q),(4,{0}))
        with self.assertRaises(Exception):
            sc.cuts([[0,1],[1,-1]],a,h,q)
