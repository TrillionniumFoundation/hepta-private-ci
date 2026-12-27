import json
import unittest

import numpy as np

from .ties import HERE,tied_graphs


class Tied(unittest.TestCase):
    def test_known(self):
        x = np.zeros((3,64),dtype=int)
        x[:,:4] = 1
        graphs,report = tied_graphs([dict(features=x)])
        self.assertEqual(report["num_maximizers"],str(3**4))
        self.assertEqual(report["objective"],8)
        for edges in graphs.values():
            self.assertFalse(any(i==j for j,i in enumerate(edges)))
            self.assertEqual(sum(e is None for e in edges),60)

    def test_disagreement(self):
        v = json.loads((HERE/"tie_results.json").read_bytes())
        t = v["topology"]
        self.assertEqual(len(t["maps"]),11)
        self.assertTrue(all(u["sum"]==182697 for u in t["maps"].values()))
        for p in v["panels"].values():
            for d in p["arms"].values():
                self.assertEqual(d["spread"]["identical"],0)
                self.assertEqual(d["spread"]["comparisons"],55)
