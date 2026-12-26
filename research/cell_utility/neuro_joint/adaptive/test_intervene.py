import json
import unittest

import numpy as np

from .intervene import HERE,contrasts


class Interventions(unittest.TestCase):
    def test_edge_isolation(self):
        seq = [dict(features=np.ones((4,64),dtype=np.int64))]
        v,stats = contrasts(seq)
        self.assertEqual(stats["ties"],64)
        for h in v.values():
            self.assertFalse(any(i==k for i,k in enumerate(h)))
        for i,u in enumerate(v["learned"]):
            self.assertEqual(u,v["removed"][i] if u!=8 else v["retained"][i])

    def test_prior(self):
        data = json.loads((HERE/"intervention.json").read_bytes())
        self.assertEqual(data["population"]["ties"],60)
        self.assertEqual(data["training"]["retained"]["edge_count"],56)
        prior = json.loads((HERE/"results.json").read_bytes())
        for k,p in data["panels"].items():
            for vals in p["metrics"].values():
                self.assertEqual(vals["learned"],dict(prior["panels"][k]["stats"]["learned"],flips=0))
                self.assertGreater(vals["removed"]["flips"],0)
