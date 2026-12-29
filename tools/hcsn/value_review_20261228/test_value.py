"""Negative and arithmetic controls for the retrospective analysis."""
import unittest

import numpy as np

from .account import dist, gather, limits, paired, utility
from .counterfactual import intervene
from .latency import feedback, pick


class CostReview(unittest.TestCase):
    def setUp(self):
        self.mu = np.array([[[.2,.4,.6,.8],[.4,.3,.8,.7]]])
        self.y = np.array([[[0.,1.,1.,1.],[0.,0.,1.,1.]]])
        self.fee = np.array([[[.1,.4,.5,.6],[.5,.1,.1,.1]]])
        self.allowed = np.array([[[True,True,False,True],[True,False,False,False]]])
        self.x = (self.mu,self.y,self.fee,self.allowed)

    def test_gather_and_hold(self):
        a = np.array([[4,0]])
        np.testing.assert_allclose(gather(self.mu,a),[[.8,0.]])
        out = utility(*self.x,a)
        np.testing.assert_allclose(out["regret"],[[0.,0.]])
        np.testing.assert_allclose(out["realized"],[[.4,0.]])
        np.testing.assert_allclose(out["charged"],[[.6,0.]])
        b = np.array([[2,1]])
        other = utility(*self.x,b)
        np.testing.assert_allclose(other["regret"],[[.2,.1]])
        np.testing.assert_allclose(other["realized"],[[.6,-.5]])

    def test_permitted_set(self):
        for k in [[3,1],[-1,0],[5,0],[1.,0.]]:
            with self.assertRaises(ValueError):
                utility(*self.x,np.array([k]))
        with self.assertRaises(ValueError):
            intervene(self.x,{0:(1,3)})
        with self.assertRaises(ValueError):
            utility(self.mu,self.y,self.fee+1.,self.allowed,np.array([[1,0]]))

    def test_mask_and_outcome(self):
        value = np.array([[0.,0.,1.,0.],[-.1,-.2,.2,.2]])
        self.assertEqual(pick(value,self.allowed[0]).tolist(),[0,0])
        self.assertEqual(pick(value,np.ones((2,4),bool)).tolist(),[3,3])
        np.testing.assert_array_equal(feedback(np.array([0,1]),self.y[0]),
                                      [[0.,0.,0.,0.],[-1.,0.,0.,0.]])

    def test_world_deletion(self):
        row = paired(np.array([1.,1.,-1.,5.]))
        self.assertEqual(row["wins_ties_losses"],[3,0,1])
        self.assertEqual(row["least_favorable_removal"],3)
        self.assertAlmostEqual(row["worst_three_average"],1/3)
        self.assertEqual(row["removing_one"],[1/3,7/3])

    def test_break_even(self):
        bound = limits(.01,.02,10)
        self.assertEqual(bound["seconds_only"],.5)
        self.assertEqual(bound["bytes_only"],.001)
        self.assertIsNone(limits(0.,.1,1)["seconds_only"])
        self.assertFalse(limits(-1.,.1,1)["nonnegative_cost_can_improve"])
        for s,b in [(0,1),(1,0),(-1,2)]:
            with self.assertRaises(ValueError):
                limits(1,s,b)

    def test_steady_window(self):
        sample = [(i*1000000,i) for i in range(1,49)]
        d = dist(sample)
        self.assertEqual(d["steady_p05_p50_p95"],[4.,25.,46.])
        self.assertEqual(d["steady_mean"],25.)
        self.assertEqual(d["first"],1.)
        with self.assertRaises(ValueError):
            dist(sample[:-1])
