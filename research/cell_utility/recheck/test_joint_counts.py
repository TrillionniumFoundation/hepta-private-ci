from pathlib import Path
import json
import unittest
from .joint_counts import order,terms,witness


class TestNeeded(unittest.TestCase):
    def test_complete(self):
        a={():4,(1,):2,(1,2):2,(1,3):7,(1,2,3):6}
        self.assertEqual(terms(a),{():4,(1,):-2,(3,):5,(2,3):-1})
        self.assertEqual(witness(a,(2,3))["scores"],["4","9/2"])
        self.assertEqual(order(terms(a)),{1:2,2:1})

    def test_pair(self):
        data=json.loads(Path(__file__).with_name("joint_counts.json").read_bytes())
        for k,v in data.items():
            for split,n in zip(("development","test"),(120,160) if k=="airline" else (276,368)):
                z=v[split]
                self.assertEqual(1+sum(z["dimensions"].values()),z["trees"])
                self.assertEqual(sum(z["by_order"].values()),n)
                self.assertTrue(all(sum(r[2:])==r[1] for r in z["coefficients"]))
                self.assertEqual(z["individual"],z["all_sources"])
            self.assertEqual(v["blind_spot"]["dev_scores"],["2","2"])
        self.assertEqual(data["airline"]["test"]["widest"]["group"],[6,10,15])
        self.assertEqual(data["retail"]["test"]["widest"]["group"],[6,8])
