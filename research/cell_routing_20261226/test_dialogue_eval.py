from itertools import product
import unittest

import numpy as np

from dialogue_eval import ceiling,rates,trials


class Evaluation(unittest.TestCase):
    def test_bound(self):
        code = np.array([0,1,2,0,1,2,1])
        x = np.eye(3,dtype=np.uint8)[code]
        y = np.asarray([1,1,1,0,0,0,0])
        stats = ceiling(x,y)
        best = max(rates(y,np.array(z,dtype=bool)[code])["balanced"]
                   for z in product((0,1),repeat=3))
        self.assertAlmostEqual(stats["balanced"],best)
        self.assertEqual(stats["min_errors"],3)

    def test_prefix(self):
        y = np.array([1,0,1,1,1,0,0])
        z = np.array([0,0,0,1,1,0,1],dtype=bool)
        r = trials(y,z,np.array([0,0,0,1,1,2,2]))
        self.assertEqual(r,dict(total=3,perfect=1,missed_some=1,prefix_sum=3,prefix_average=1.))
