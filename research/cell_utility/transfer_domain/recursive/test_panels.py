import json
from pathlib import Path
import unittest
import numpy as np
from scipy.sparse import csr_matrix

from .panels import ARM,assess,effect


class Shift(unittest.TestCase):
    def test_bounds(self):
        rng = np.random.default_rng(67164)
        draws = rng.integers(0,17,(12000,17))
        d = effect(np.arange(17),draws)
        self.assertLess(d["adjusted"][0],d["ci"][0])
        self.assertGreater(d["adjusted"][1],d["ci"][1])
        self.assertEqual(effect(np.zeros(17),draws)["adjusted"],[0,0])

    def test_support_mix(self):
        anchor = np.eye(65,dtype=np.int64)[:64]
        m = np.eye(65,dtype=np.int64)[:,-1:]
        x = np.eye(65,dtype=np.int64)[-3:]
        keys = np.array(["a","a","b"])
        w = np.zeros((65,2),dtype=np.int64)
        result = assess(x,np.array([1,0,1]),keys,"telecom",["a","b"],
                        np.array([[0,1],[1,1]]),w,w+1,w,anchor,m,csr_matrix(m.T))
        self.assertEqual(set(result["scores"]),set(ARM))
        self.assertEqual(result["scores"]["span"]["routes"],1)

    def test_shift(self):
        x = json.loads(Path(__file__).with_name("shift.json").read_bytes())
        self.assertEqual(len(x["previous"]),5)
        self.assertEqual(len(x["panels"]),11)
        self.assertEqual(sum(p["steps"] for p in x["panels"].values()),x["rows"])
        self.assertEqual((x["counts"]["span"]["passed"],x["counts"]["span"]["adjusted_pass"]),(6,6))
        self.assertFalse(x["primary"])
        self.assertTrue(all(p["scores"]["span"]["passed"] for p in x["previous"].values()))
        for name,p in x["panels"].items():
            if "no-user" in name:
                self.assertEqual(p["scores"]["span"]["routes"],p["steps"])
