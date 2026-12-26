"""Independent source aggregation and prior replay checks."""
import json
import unittest

import numpy as np

from .fit import EPS, HERE, RESIDUAL, program
from .scoring import CONTRASTS, DRAWS, LAYERS, PRIMARY, SEED, SPLITS


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fit = json.loads((HERE/"training.json").read_text())
        cls.out = json.loads((HERE/"results.json").read_text())
        cls.old = json.loads((RESIDUAL/"results.json").read_text())

    def test_models(self):
        self.assertEqual(self.fit["program"], program())
        self.assertEqual(self.fit["archive"], self.out["archive"])
        self.assertEqual(self.fit["prior"], self.old["archive"])
        self.assertEqual(self.out["draws"], DRAWS)
        for k, counts in self.fit["method_count"].items():
            self.assertEqual(sum(counts), self.fit["metadata"][k])
        self.assertLess(self.fit["training_error"], EPS)
        self.assertLess(self.out["previous_error"], EPS)

    def test_baselines(self):
        for split, panel in self.out["panels"].items():
            for layer, view in panel["layers"].items():
                old = self.old["panels"][split]["tables"][layer]
                self.assertEqual(old["coverage"], view["coverage"])
                b = view["brier"]
                self.assertTrue(all(0 <= v <= 1 for v in b.values()))
                # Weighted sums of ones can differ from one by a few ulps.
                diag = view["diagnostics"]
                self.assertTrue(all(-1e-13 <= v <= 1+1e-13 for v in diag.values()))
                for key, name in (("global", "global"), ("reset", "reset"),
                                  ("x_old_pool", "wide_pooled"), ("x_old_service", "wide_visible")):
                    self.assertAlmostEqual(old["tasks"]["actual"]["brier"][name], b[key])
                if layer.endswith("novel"):
                    for k in ("matched_same", "plain_same"):
                        self.assertAlmostEqual(diag[k], 1., places=13)
                    for k in ("cue_match", "x_match", "m_match"):
                        self.assertEqual(diag[k], 0.)
                    for k in ("x", "m", "s"):
                        self.assertEqual(b[k+"_service"], b[k+"_pool"])
                    self.assertEqual(b["s_service"], b["matched_perm"])

    def test_increments(self):
        for panel in self.out["panels"].values():
            for view in panel["layers"].values():
                b, c = view["brier"], view["comparisons"]
                for k, (ref, model) in CONTRASTS.items():
                    self.assertAlmostEqual(b[ref]-b[model], c[k]["gain"])
                self.assertAlmostEqual(c["visible_x"]["gain"] - c["old_visible_x"]["gain"],
                                       c["phase_service"]["gain"] - c["phase_pool"]["gain"])
                self.assertAlmostEqual(c["pooled"]["gain"],
                                       c["visible_x"]["gain"]+c["service_code"]["gain"]+
                                       b["s_pool"]-b["x_pool"])

    def test_bootstrap(self):
        for split, panel in self.out["panels"].items():
            for j in range(5):
                if j == 4:
                    n, c, seed = panel["common"], panel["switch_minus_stable"], 9
                else:
                    layer = panel["layers"][LAYERS[j]]
                    n, c, seed = layer["coverage"]["sources"], layer["comparisons"], j
                rng = np.random.default_rng([SEED, SPLITS.index(split), seed])
                counts = rng.multinomial(n, np.full(n, 1/n), DRAWS)
                for k, row in c.items():
                    gap = np.array(row["by_source"])
                    self.assertEqual(len(gap), n)
                    self.assertAlmostEqual(row["gain"], gap.mean())
                    self.assertEqual((gap > 0).sum(), row["wins"])
                    self.assertAlmostEqual(row["lower"], np.quantile(counts @ gap/n, .05/16))
                    if j < 2 and k in PRIMARY:
                        accepted = bool(row["gain"] >= .001 and row["wins"] > n/2 and row["lower"] > 0)
                        self.assertEqual(self.out["gates"][split][LAYERS[j]][k], accepted)
