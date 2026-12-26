import unittest
from itertools import product

import numpy as np

from talk_stream import Incremental,ranking


class Streaming(unittest.TestCase):
    def test_ties(self):
        y = np.array([1,0,0,1])
        same = ranking(y,np.zeros(4))
        self.assertEqual(same["auc"],.5)
        self.assertEqual(same["threshold_ceiling"],.5)
        self.assertEqual(ranking(y,1-y)["auc"],0)
        self.assertEqual(ranking(y,y)["auc"],1.)
        self.assertEqual(ranking(y,y)["threshold_ceiling"],1.)

    def test_delayed(self):
        history = np.array([1.,0.])
        results = []
        changed = []
        for labels in product([0.,1.],repeat=2):
            state = Incremental()
            state.release(np.empty((2,0)),np.ones((2,2)),np.ones(2)*.5,history)
            results.append(state.predict(np.ones((2,2)),np.full(2,.5)))
            state.release(np.ones((2,2)),np.ones((2,2)),np.full(2,.5),np.array(labels))
            changed.append(float(state.predict(np.ones((1,4)),np.full(1,.5))[0]))
        np.testing.assert_allclose(results,.5)
        self.assertLess(changed[0],changed[-1])

    def test_block_erase(self):
        rng = np.random.default_rng(701)
        for d in (1,4,8):
            x = rng.normal(size=(24,d))
            x[1:4] = x[0]
            k = x@x.T
            y = rng.integers(0,2,len(x))
            p = rng.random(len(x))
            a = Incremental()
            lo = 0
            for hi in (4,6,15,16,24):
                cross = k[lo:hi,:lo]
                a.release(cross,k[lo:hi,lo:hi],p[lo:hi],y[lo:hi])
                direct = np.linalg.solve(np.eye(d)+x[:hi].T@x[:hi],x[:hi].T@(y[:hi]-p[:hi]))
                np.testing.assert_allclose(x[:hi].T@a.alpha,direct,atol=1e-12)
                np.testing.assert_allclose(a.m@(np.eye(hi)+k[:hi,:hi]),np.eye(hi),atol=1e-12)
                lo = hi
            for n in (4,2,9,1,8):
                a.drop_first(n)
                p,y,k = p[n:],y[n:],k[n:,n:]
                np.testing.assert_allclose(a.m,np.linalg.inv(np.eye(len(y))+k),atol=1e-12)
                np.testing.assert_allclose(a.alpha,a.m@(y-p),atol=1e-12)

    def test_bad_removal(self):
        a = Incremental()
        with self.assertRaises(ValueError):
            a.drop_first(1)

    def test_integer_after_balanced_prefix(self):
        from talk_tie import exact_stream
        y = np.array([0,1,0,1,1,0,1,0])
        groups = np.array([0,0,1,2,2,3,3,3])
        a = exact_stream(y,groups,np.arange(4))
        # Prefix margins are 0,0,-1,1. Each group is predicted at once.
        self.assertEqual(a["tie_rows"],3)
        self.assertEqual(a["score"][:2],[4,2])
        self.assertLess(a["peak"],1e-12)
