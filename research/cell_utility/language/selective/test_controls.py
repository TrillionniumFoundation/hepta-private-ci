import json
from pathlib import Path
import unittest
import numpy as np

from .controls import block,calibrated,gaps,veto
from .study import neutral


class Selective(unittest.TestCase):
    def test_negation(self):
        for s in ("Please don't do this","I can't","it is not here","cannot"):
            self.assertTrue(veto(s))
        for s in ("can it arrive","yesterday","nozzle","donate"):
            self.assertFalse(veto(s))
        self.assertEqual(block(np.arange(4),np.ones(4,dtype=bool)).tolist(),[0,3,3,3])

    def test_class_condition(self):
        y = np.array([0,1,2,3])
        z = np.array([[0,2,1,0],[0,7,0,0],[0,5,4,0],[0,0,2,0]])
        query = np.array([[0,1,0,0],[0,2,0,0],[0,0,2,0],[0,0,3,0]])
        masks,counts = calibrated(z,y,query)
        self.assertEqual(gaps(z,1).tolist(),[1,7,1,-2])
        self.assertEqual(counts["1"]["n"],3)
        self.assertEqual(masks[1].tolist(),[True,False,True,True])
        self.assertEqual(masks[2].tolist(),[True,True,True,False])

    def test_feedback_limits(self):
        self.assertEqual(neutral(5796,561,94,9)["granted_min"],85)
        self.assertEqual(neutral(5796,561,94,10)["granted_min"],84)
        for args in [(3,4,1,0),(5,2,4,1),(5,3,1,2),(3,3,2,1),(5,4,2,-1)]:
            with self.assertRaises(ValueError):
                neutral(*args)

    def test_ledgers(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(len(r["neutral"]),33)
        self.assertEqual(r["calibration"]["calibration"],15664-1728)
        for name,d in r["arms"].items():
            self.assertEqual(d["refusal_effects"],0)
            if name=="oracle":
                continue
            for k,key in (("1","wrong_cancel"),("2","wrong_address")):
                self.assertEqual(sum(d["by_negative_intent"][k].values()),d[key])
            self.assertEqual(d["completed"]+2*d["lost_correct"],r["arms"]["baseline"]["completed"])
            self.assertEqual(d["combined"],d["joint_pass"] and r["probes"][name]["denied_changes"]==0)
