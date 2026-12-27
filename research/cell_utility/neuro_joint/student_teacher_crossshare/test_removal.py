import unittest
from .removal import subset_actions,shapley,bills
import numpy as np


class Counterfactual(unittest.TestCase):
    def test_dissent(self):
        lanes=[[(2,2)]*24,[(2,0)]*24,[(3,2)]*24]
        for arm in ("full","demand"):
            x=subset_actions(lanes,(1,3,20),arm,[2,3],True)
            self.assertEqual(x[0].tolist(),[0,1,0,0,0,1,0,0])
            self.assertEqual(x[1].tolist(),[0,0,0,0,1,1,1,1])
            self.assertFalse(subset_actions(lanes,(1,3,20),arm,[2,3],False).any())

    def test_coalition(self):
        self.assertEqual(shapley([0,3,0,0,0,3,0,0]),["3/2","-3/2","0"])

    def test_empty_is_free(self):
        prices=bills(("full","H",(1,3,20),"pure"),np.zeros((3,2,3,25,6),dtype=np.int64),3)
        self.assertEqual(prices[0,1],0)
        self.assertTrue(np.all(prices[1:,1]==4))
