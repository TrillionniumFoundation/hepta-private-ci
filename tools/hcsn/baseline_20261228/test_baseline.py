"""Data-free recurrence, causal prefix, and numerical equivalence regressions."""
from itertools import product
import json
import unittest
import numpy as np

from .engine import ARMS,Engine,ROOT,flatten
from .oracle import forecast,witness
from .measure import acceptable,metrics


class Baselines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine()

    def test_prefix(self):
        s = [1,0,0,1,1,1,0]*5
        changed = s[:17]+[1-y for y in s[17:]]
        p,_ = self.engine.predict([dict(y=s)],1)
        q,_ = self.engine.predict([dict(y=changed)],1)
        for name in ARMS:
            np.testing.assert_array_equal(p[name][:10],q[name][:10])

    def test_independent(self):
        for s in ([0]*128,[1]*128,[1,0]*64,[0,1,0,0,1,1,1,0,1]*12):
            expected = forecast(s)
            actual,_ = self.engine.predict([dict(y=s)],1)
            for name in ARMS:
                np.testing.assert_allclose(actual[name],expected[name],atol=1.e-12,rtol=0)

    def test_collapse(self):
        rows = [dict(y=list(v)) for v in product((0,1),repeat=10)]
        ps,_ = self.engine.predict(rows,1)
        for k in ("static8","no_cross"):
            np.testing.assert_allclose(ps[k],ps["diagonal"],rtol=0,atol=1.e-12)
        np.testing.assert_allclose(ps["diagonal_plus"],ps["no_cross_plus"],atol=1.e-12,rtol=0)
        self.assertGreater(max(abs(ps["select8"]-ps["diagonal"])),.02)
        self.assertGreater(max(abs(ps["renew"]-ps["no_cross"])),.001)

    def test_operators(self):
        self.assertTrue(all(abs(x)>1.e-4 for x in witness().values()))

    def test_reject(self):
        for seq in ([1]*8,[1]*129,[3]*16,[-1]*16):
            with self.assertRaises(ValueError):
                flatten([dict(y=seq)])

    def test_scoring(self):
        make = lambda name,tail:dict(repo=name,y=[0]*8+tail)
        rows = [make("x",[0,1]),make("x",[0,1]),make("y",[0,1,1,1])]
        score,by_repo = metrics(rows,np.array([.5,.5,.5,.5,0.,1.,1.,1.]))
        self.assertEqual(score["accuracy"],.75)
        self.assertEqual(score["brier"],.125)
        self.assertEqual(score["counts"],[1,0,2,5])
        self.assertEqual(score["ece"],0.)
        self.assertTrue(acceptable(score,score))
        self.assertFalse(acceptable({**score,"balanced":0.},score))

    def test_archived(self):
        summary = json.loads((ROOT/"summary.json").read_bytes())
        self.assertLess(max(summary["collapse"].values()),1.e-12)
        self.assertEqual(len(summary["names"]),28)
        self.assertEqual(summary["groups"]["renew"]["events"],7955)


if __name__=="__main__":
    unittest.main()
