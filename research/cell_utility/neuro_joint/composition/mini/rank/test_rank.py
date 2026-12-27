import json
import os
from pathlib import Path
from unittest import TestCase,skipUnless

import numpy as np

from .study import K, TAGS, compare, empirical, oracle, run, weights


HERE = Path(__file__).parent


class EmpiricalTests(TestCase):
    def test_task_weighting_and_conditional_optimum(self):
        y = np.array([0,0,1,2])
        w = weights([0,0,0,1])
        np.testing.assert_allclose(w,[1/6,1/6,1/6,.5])
        p = empirical(y,w)
        np.testing.assert_allclose(p[:3],[1/3,1/6,.5])
        coarse = oracle([0]*4,y,w)
        self.assertAlmostEqual(coarse["hit_ceiling"],.5)
        self.assertAlmostEqual(coarse["brier_floor"],1-p@p)
        fine = oracle([0,0,1,2],y,w)
        self.assertAlmostEqual(fine["hit_ceiling"],1.)
        self.assertAlmostEqual(fine["brier_floor"],0.)

    def test_top_decomposition(self):
        p = np.zeros(K)
        p[:3] = [.3,.2,.5]
        clean = np.eye(K)[:1]
        noisy = np.eye(K)[:3]
        out = compare(p,{k:(noisy if k==TAGS[-1] else clean) for k in TAGS})
        report = out[TAGS[-1]]
        self.assertAlmostEqual(report["changed_hit"],.35)
        self.assertAlmostEqual(report["change"],2/3)
        self.assertAlmostEqual(report["improved"],.2/3)
        self.assertAlmostEqual(report["lost"],.1/3)
        self.assertAlmostEqual(report["hit_regret"],.5-1/3)

    def test_monotone(self):
        saved = json.loads((HERE/"results.json").read_text())
        old = json.loads((HERE.parent/"position"/"results.json").read_text())
        order = ["global_constant","domain","last_category","last_symbol","history"]
        for k in ("brier_floor","error_floor"):
            self.assertTrue((np.diff([saved["limits"][q][k] for q in order])<=0).all())
        for tag in TAGS:
            for k in ("hit","brier"):
                self.assertAlmostEqual(saved["totals"][tag][k],
                      old["fresh"]["panels"]["0"][tag]["overall"][k],places=13)

    @skipUnless(os.environ.get("MINI_TREE"),"requires public pinned simulations")
    def test_full(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),json.loads((HERE/"results.json").read_text()))
