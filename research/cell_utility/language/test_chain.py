import json
import unittest
import numpy as np

from .chain import HERE, admissions, agree


class Handoff(unittest.TestCase):
    def test_disagreement(self):
        x = np.array([0,1,1,3])
        p = agree(x,[0,1,2,3],[1,1,2,3])
        self.assertEqual(p.tolist(),[3,1,3,3])
        self.assertEqual(admissions(p,np.array([0,3,1,3]))["wrong_cancel"],1)

    def test_accounting(self):
        r = json.loads((HERE/"chain.json").read_bytes())
        for v in r["arms"].values():
            self.assertEqual(v["refusal_effects"],0)
            self.assertEqual(v["completed"],v["entered"])
            self.assertEqual(v["handoffs"]+v["wrong_selected_topic"]+v["entered"]//2,r["n"])
            self.assertEqual(v["outside_handoff"]+v["wrong_outside"],r["n"]-r["targets"])
