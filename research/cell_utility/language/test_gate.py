import unittest

import numpy as np

from .gate import classify,cutoff


class Gate(unittest.TestCase):
    def test_rank_and_nonnegative(self):
        self.assertEqual(cutoff(np.arange(512)),487)
        self.assertEqual(cutoff(-np.arange(512)),0)
        with self.assertRaises(ValueError):
            cutoff([1,2])

    def test_ties_rejected(self):
        s = np.array([[8,2,3,5,0],[2,8,3,-1,4],[9,9,7,2,2],[0,0,0,0,0]])
        self.assertEqual(classify(s,3)[0].tolist(),[3,1,3,3])
        self.assertEqual(classify(s,0)[0].tolist(),[0,1,3,3])
