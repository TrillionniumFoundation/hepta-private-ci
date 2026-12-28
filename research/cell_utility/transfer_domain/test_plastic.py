import unittest

import numpy as np

from .plastic import fit, leaf_ids, performance, predict, proposal, replay, weights


class Plastic(unittest.TestCase):
    def test_task_mass(self):
        y = np.array([1,1,1,0])
        v = weights(y)
        self.assertEqual((v.sum(),v[-1]),(4,2))
        np.testing.assert_array_equal(weights(np.ones(5,int)),np.ones(5))

    def test_gain_and_leaf(self):
        x = np.zeros((50,65),int)
        x[:,64] = 1
        x[:16,4] = 1
        x[16:31,7] = 1
        y = x[:,4]
        self.assertEqual(proposal((x,y,np.ones(50)),()),(0,4))
        self.assertEqual(list(np.bincount(leaf_ids(x,[(0,4),(0,7)]))),[19,16,15])
        h = fit((x,y,np.ones(50)),((0,0),))
        self.assertEqual(h[0],h[1])
        self.assertEqual((predict(x,((0,0),),h)==y).sum(),50)

    def test_no_self_training(self):
        x = np.ones((3,65),int)
        stream = [(x,np.zeros(3,int))]*16
        a,b = [replay([stream+[(x,np.full(3,k,int))]],"tree",{}) for k in (0,1)]
        self.assertEqual(a["models"],b["models"])
        self.assertNotEqual(a["overall"],b["overall"])

    def test_minor_and_abstain(self):
        r = performance([(np.array([0,1]),np.array([1,-1])),(np.zeros(2,int),np.zeros(2,int))])
        self.assertEqual((r["accuracy"],r["minority"],r["mixed"]),(.5,0,1))
        self.assertEqual(r["confusion"],[[2,1,0],[0,0,1]])
