import json
from unittest import TestCase

import numpy as np

from .fit import HERE
from .scoring import BASELINES,bounds_transfer,claims


class InteractionEvidence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = json.loads((HERE/"frozen.json").read_text())
        cls.r = json.loads((HERE/"results.json").read_text())

    def test_provenance(self):
        prior = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(self.f["stamp"],self.r["stamp"])
        self.assertEqual(self.r["corpus"],prior["corpus"])

    def test_floor(self):
        for name,panel in self.r["interventions"].items():
            self.assertEqual(panel["anchors"]+panel["unpaired"],self.r["corpus"]["dialogues"])
            self.assertEqual(panel["synthetic_rows"],36*panel["anchors"])
            self.assertAlmostEqual(panel["nonstandard_norm"]/panel["synthetic_rows"],
                                   panel["nonstandard_fraction"])
            self.assertLess(panel["max_missing_contrast"],1e-10)
            self.assertLessEqual(panel["lower_bound_numeric"],panel["actual_mse_numeric"])
            bounds = bounds_transfer(panel,self.f["conditions"][name],self.f["chosen"])
            self.assertEqual(panel["bounds"],bounds)
            self.assertAlmostEqual(bounds["uniform_missed"],12/28)
            self.assertAlmostEqual(bounds["rings"]["numeric"]["floor"],panel["lower_bound_numeric"])

    def test_dialogue_weight(self):
        group = self.r["natural"]
        counts = [self.r["corpus"]["parts"][k]["dialogues"] for k in ("A","B")]
        scores = group["scores"]
        for name,row in scores.items():
            self.assertAlmostEqual(np.average(row["halves"],weights=counts),row["brier"])
            if name in BASELINES:
                for k in ("brier","hit"):
                    self.assertAlmostEqual(scores["selected"][k]-row[k],group["paired"][name][k][0])
        for k in ("brier","hit","balanced"):
            baseline = np.mean([scores[f"random_{j}"][k] for j in range(12)])
            self.assertAlmostEqual(scores["random"][k],baseline)
        self.assertEqual(self.r["tests"],claims(group,self.r["interventions"]))
        self.assertEqual(self.r["passed"],all(self.r["tests"].values()))
