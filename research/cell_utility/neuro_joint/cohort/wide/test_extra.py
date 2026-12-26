"""Rebuild the supplementary and combined sensitivity checks from published results."""
import json
import unittest

import numpy as np

from .fit import EPS, HERE
from .normalized import audit_both, signature
from .scoring import CONTRASTS, DRAWS, LAYERS, PRIMARY, SEED, SPLITS


def read(key):
    return json.loads((HERE/(key+".json")).read_text())


class Supplement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.other = read("results"), read("normalized_results")
        cls.fit, cls.orig = read("normalized_training"), read("training")

    def test_changed_only_supplement(self):
        self.assertEqual(self.fit["program"], signature())
        self.assertEqual(self.fit["archive"], self.other["archive"])
        self.assertLess(self.fit["training_error"], EPS)
        self.assertLess(self.other["previous_error"], EPS)
        for k, digest in self.fit["archive"].items():
            self.assertEqual(digest == self.orig["archive"][k], k not in ("s", "m"))
        for phase in ("stable", "switch"):
            original = self.orig["method_count"][phase]
            now = self.fit["method_count"][phase]
            self.assertEqual(sum(original), original[-1])
            self.assertEqual(sum(now), sum(original))
            self.assertGreater(np.count_nonzero(now), 1)

    def test_primary(self):
        for split, panel in self.other["panels"].items():
            for j, name in enumerate(LAYERS):
                tables = panel["layers"][name]
                n = tables["coverage"]["sources"]
                rng = np.random.default_rng([SEED, SPLITS.index(split), j])
                counts = rng.multinomial(n, np.full(n, 1/n), DRAWS)
                raw = self.raw["panels"][split]["layers"][name]["brier"]
                self.assertAlmostEqual(raw["matched_perm"], raw["plain_perm"])
                for k, m in tables["comparisons"].items():
                    a, b = CONTRASTS[k]
                    self.assertAlmostEqual(tables["brier"][a]-tables["brier"][b], m["gain"])
                    self.assertAlmostEqual(np.quantile(counts @ m["by_source"]/n, .05/16), m["lower"])
                    if j < 2 and k in PRIMARY:
                        self.assertEqual(m["gain"] >= .001 and m["wins"] > n/2 and m["lower"] > 0,
                                         self.other["gates"][split][name][k])

    def test_combined(self):
        self.assertEqual(audit_both(self.raw, self.other["panels"]), self.other["audit32"])
        for split, a in self.other["audit32"].items():
            for name, block in a.items():
                for key, report in (("raw", self.raw), ("normalized", self.other)):
                    rows = report["panels"][split]["layers"][name]["comparisons"]
                    for metric, m in block[key].items():
                        self.assertLessEqual(m["lower"], rows[metric]["lower"]+1e-15)
                        if m["passed"]:
                            self.assertTrue(rows[metric]["passed"])
