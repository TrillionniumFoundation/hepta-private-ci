import unittest
import numpy as np
from .protocol import REPOS,select
from .controller import basic,hazard,propose
from .replay import summary


class Checks(unittest.TestCase):
    def test_causality(self):
        rng = np.random.default_rng(200)
        y = rng.integers(2,size=66)
        h = rng.uniform(-.2,.2,size=(len(y),32)).astype(np.float32)
        a,b = h[:2].copy()
        first = propose(y,h,a,b)
        for cut in (1,8,36,55):
            other = y.copy()
            other[cut:] = 1-y[cut:]
            latent = h.copy()
            latent[cut:] *= -1
            changed = propose(other,latent,a,b)
            for k in first[0]:
                np.testing.assert_array_equal(first[0][k][:cut],changed[0][k][:cut])
            for x,z in zip(first[1:],changed[1:],strict=True):
                np.testing.assert_array_equal(x[:cut],z[:cut])

    def test_filter(self):
        y = np.array([0,1,1,0,1,1])
        np.testing.assert_allclose(hazard(y,0),basic(y)['constant'])
        np.testing.assert_array_equal(hazard(y,1),.5)
        np.testing.assert_allclose(hazard(y,1/16)+hazard(1-y,1/16),1.)

    def test_selection(self):
        records = {k:[] for k in REPOS}
        u = [(j,12,j,'failure') for j in range(50)]
        records[REPOS[0]] = [u,u+[(101,12,38,'success'),(102,12,42,'success')]]
        rows = select(records)
        self.assertEqual(len(rows),1)
        self.assertEqual(len(rows[0]['run_ids']),48)
        self.assertNotIn(38,rows[0]['run_ids'])
        self.assertNotIn(42,rows[0]['run_ids'])

    def test_cluster(self):
        rows = [dict(repo=k,n=n,loss=dict(inside=x,base=.25))
                for k,n,x in [('A',50,.1),('A',100,.3),('B',40,.6)]]
        out = summary(rows)
        self.assertEqual(out['methods']['inside']['repository_mean'],.4)
        self.assertEqual(out['methods']['base']['inside_wins'],1)
