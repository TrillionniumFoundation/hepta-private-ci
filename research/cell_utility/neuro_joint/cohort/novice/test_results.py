"""Verify old losses, fixed designs, source weights and effect signs from public aggregates."""
import json
import unittest

import numpy as np

from .fit import ARMS, EPS, HERE, LAMBDA, N, program
from .scoring import DRAWS, GROUPS, PRIMARY, SEED, drift


class Summary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = json.loads((HERE/"training.json").read_text())
        cls.results = json.loads((HERE/"results.json").read_text())
        cls.panels = cls.results["panels"]

    def test_model_reconstruction(self):
        self.assertEqual(self.frozen["program"], program())
        self.assertEqual(self.frozen["archive"], self.results["archive"])
        self.assertEqual(self.frozen["n"], list(N))
        self.assertEqual(self.frozen["arms"], list(ARMS))
        self.assertEqual(self.frozen["penalties"], list(LAMBDA))
        self.assertLessEqual(self.frozen["old_error"], EPS)
        self.assertAlmostEqual(drift(self.panels), self.results["old_error"])

    def test_zero_budget(self):
        for panel in self.panels.values():
            zero = panel["stages"]["0"]["brier"]
            self.assertEqual(zero["0.5"], zero["4.0"])
            for m in zero.values():
                self.assertAlmostEqual(m["half"], .25)
                self.assertAlmostEqual(m["quarter"], .0625+.5*m["local"])
                self.assertEqual(m["global"], m["centroid"])
                self.assertEqual(m["global"], m["nearest4"])

    def test_equal_novice_budgets(self):
        for panel in self.panels.values():
            stages = panel["stages"]
            self.assertEqual(set(stages), set(map(str, N)) | {"novice", "online"})
            for reg in ("0.5", "4.0"):
                for k, s in stages.items():
                    arms = ARMS if k in ("online", "16") else ARMS[:-1]
                    self.assertEqual(set(s["brier"][reg]), set(arms))
                for arm, value in stages["novice"]["brier"][reg].items():
                    actual = np.mean([stages[k]["brier"][reg][arm] for k in ("1", "2", "4", "8")])
                    self.assertAlmostEqual(actual, value)

    def test_source_contrasts(self):
        for name, panel in self.panels.items():
            n = panel["sources"]
            counts = np.random.default_rng([SEED, GROUPS.index(name)]).multinomial(n, np.full(n, 1/n), DRAWS)
            for k, stage in panel["stages"].items():
                for reg, row in stage["versus"].items():
                    scores = stage["brier"][reg]
                    gap = np.array(row["by_source"])
                    self.assertAlmostEqual(row["gain"], scores["local"]-scores["global"])
                    self.assertAlmostEqual(row["gain"], gap.mean())
                    self.assertEqual(row["wins"], int((gap > 0).sum()))
                    self.assertAlmostEqual(np.quantile(counts @ gap/n, .05/9), row["lower"])
                    passed = row["gain"] >= .001 and row["wins"] > n/2 and row["lower"] > 0
                    self.assertEqual(row["passed"], passed)
                    if reg == "0.5" and k in PRIMARY and name in GROUPS[:3]:
                        self.assertEqual(passed, self.results["gates"][name][k])

    def test_decomposition_sign(self):
        for panel in self.panels.values():
            for s in panel["stages"].values():
                d, means = s["decomposition"], s["brier"]
                self.assertAlmostEqual(d["original"], means["4.0"]["global"]-means["0.5"]["local"])
                self.assertAlmostEqual(d["original"], d["prior"]+d["penalty"])
                self.assertAlmostEqual(d["prior"], -np.mean([r["gain"] for r in s["versus"].values()]))

    def test_domain_weights(self):
        self.assertEqual((self.panels["absent"]["sources"], self.panels["related"]["sources"]), (6, 7))
        for stage in self.panels["test"]["stages"]:
            for reg in ("0.5", "4.0"):
                rows = {}
                for panel in ("test", "dev"):
                    p = self.panels[panel]
                    gaps = p["stages"][stage]["versus"][reg]["by_source"]
                    for k, value in zip(p["services"], gaps, strict=True):
                        rows.setdefault(k, []).append(value)
                for layer in ("absent", "related"):
                    panel = self.panels[layer]
                    lhs = panel["stages"][stage]["versus"][reg]["by_source"]
                    rhs = [np.mean(rows[k]) for k in panel["services"]]
                    np.testing.assert_allclose(lhs, rhs, atol=1e-14)
