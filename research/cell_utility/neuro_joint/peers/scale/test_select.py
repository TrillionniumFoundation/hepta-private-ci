import json
from pathlib import Path
import unittest

import numpy as np

from .select import choose,minimum,sign_agreement


class TestSelection(unittest.TestCase):
    def test_tie_break(self):
        loss = np.array([1,.2,.2,.2-5e-13])
        self.assertEqual(minimum(loss,range(4)),1)
        self.assertEqual(minimum(loss,[0,2,3]),2)
        self.assertEqual(minimum(loss,[0,3]),3)

    def test_selection(self):
        x = np.array([.8,.7,.5,.6,.4,.1,.2,.05])
        scores = np.tile(x[:,None],(1,9))
        a,w,r,allowed = choose(scores)
        self.assertEqual((a["best"],a["greedy"],a["limited"],a["safe"]),(7,7,5,0))
        self.assertFalse(allowed)
        self.assertGreater(r,1)
        ref = np.exp(-4.5*x)
        np.testing.assert_allclose(w,ref/ref.sum())
        a,_,_,allowed = choose(np.tile(np.array([1,0,.9,1])[:,None],(1,100)))
        self.assertTrue(allowed)
        self.assertEqual(a["safe"],1)

    def test_trap(self):
        a,_,_,_ = choose(np.array([[.2],[.3],[.4],[0.]]))
        self.assertEqual((a["greedy"],a["best"]),(0,3))

    def test_signs(self):
        a,b = np.array([1.,0.,1.,.5]),np.array([1.,2.,1.,.5])
        self.assertEqual(sign_agreement(a,b).tolist(),[[1,0,1],[0,1,0],[1,0,0]])

    def test_record(self):
        r = json.loads(Path(__file__).with_name("select_results.json").read_bytes())
        for v in r["results"].values():
            for item in v.values():
                arms = item["arms"]
                self.assertFalse(item["passes"])
                self.assertAlmostEqual(arms["safe"]["brier"],arms["local"]["brier"])
                self.assertEqual(sum(map(sum,item["signs"])),45056)
                self.assertLessEqual(arms["oracle"]["brier"],
                                     min(a["brier"] for k,a in arms.items() if k!="mix")+1e-12)
                self.assertLess(arms["greedy"]["minus_local"]["interval"][1],0)
