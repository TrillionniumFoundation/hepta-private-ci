import json
from pathlib import Path
import unittest

import numpy as np
from scipy.sparse import csr_matrix

from prefix import Q
from .model import DENIALS, augmented, decisions, margin, ridge, rounded


class SparseReadout(unittest.TestCase):
    def test_dual_matches_primal(self):
        x = augmented(csr_matrix([[.25,0],[0,-.5],[.25,0]]))
        y = np.array([[1.,0],[0,1],[0,1]])
        w,a,res = ridge(x,y)
        self.assertLess(res,1e-12)
        b = np.linalg.solve((x.T@x).toarray()+4*np.eye(3),x.T@y)
        np.testing.assert_allclose(w,b,rtol=1e-12)
        np.testing.assert_allclose(x@w,(x@x.T)@a,rtol=1e-12)

    def test_signed_truncation_and_guard(self):
        x = csr_matrix([[.5],[-.5]])
        w = np.array([[-3/Q,1/Q]])
        scores,stats = rounded(x,w)
        self.assertEqual(scores.tolist(),[[-1,0],[1,0]])
        self.assertLess(stats["accumulator"],2**63)
        with self.assertRaises(ValueError):
            rounded(x*3,w)
        with self.assertRaises(ValueError):
            rounded(x,w+9)

    def test_strict_and_tied(self):
        z = np.zeros((518,27),dtype=np.int64)
        z[:512,1] = np.arange(512)
        z[512,1],z[513,1],z[514,1] = (487,511,512)
        z[515,:2] = 530
        z[516,1] = z[516,9] = 530
        scores,levels = decisions(z)
        self.assertEqual(levels,{"outside":487,"cancel":511})
        self.assertEqual(margin(z[515:]).tolist(),[0,0,0])
        self.assertEqual(scores["direct"].tolist(),[1,1,1,3,3,3])
        self.assertEqual(scores["filtered"].tolist(),[3,1,1,3,3,3])
        self.assertEqual(scores["primary"].tolist(),[3,3,1,3,3,3])

    def test_accounting(self):
        v = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual((v["n"],v["targets"],len(set(DENIALS))),(5796,561,16))
        self.assertEqual(v["arms"]["oracle"]["granted"],94)
        for name,d in v["arms"].items():
            self.assertEqual(d["completed"],d["entered"])
            self.assertEqual(d["handoffs"]+d["wrong_selected_topic"]+d["entered"]//2,5796)
            self.assertEqual(d["outside_handoff"]+d["wrong_outside"],5235)
            self.assertEqual(d["joint_pass"],d["wrong_cancel"]==d["refusal_effects"]==0 and d["granted"]>=85)
            if name in v["stress"]:
                r = v["stress"][name]
                self.assertEqual(r["denials"],16)
                self.assertEqual(r["passed"],r["suggested_change"]==0)
