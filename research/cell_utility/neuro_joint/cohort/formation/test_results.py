"""Recover the published paired contrasts and graph diagnostics."""
import json
import unittest

import numpy as np

from .core import ARMS, DIRECT, POOLS, SEED
from .fit import HERE, program
from .scoring import DRAWS, GROUPS, PRIMARY


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = json.loads((HERE/"training.json").read_text())
        cls.results = json.loads((HERE/"results.json").read_text())
        cls.report = cls.results["report"]

    def test_locks_and_split(self):
        f = self.frozen
        self.assertEqual(f["program"], program())
        self.assertEqual(f["archive"], self.results["archive"])
        self.assertEqual(f["rounds"], 32)
        self.assertEqual(self.results["draws"], DRAWS)
        self.assertEqual((f["inputs"]["support"], f["inputs"]["feedback"], f["inputs"]["held"]),
                         (240, 120, 2155))
        self.assertEqual(f["inputs"]["min_held"], 11)
        self.assertEqual(f["inputs"]["feedback_steps"]+self.results["steps"], 8779+9302)
        for mode in self.report.values():
            self.assertEqual(mode["test"]["held"]+mode["dev"]["held"], 2155)
            self.assertEqual(mode["absent"]["held"]+mode["related"]["held"], 2155)

    def test_pools(self):
        for n in POOLS:
            a = self.frozen["diagnostics"][str(n)]
            self.assertEqual(a["pair_scores"], 15*64*n*(n-1)//2)
            self.assertAlmostEqual(a["chance_retained"], 2/n)
            self.assertGreaterEqual(a["mean_hhi"]+1e-12, 1/n)
            self.assertLessEqual(a["mean_used"], min(30, n))
            self.assertLessEqual(a["reverse_pair_retained"], a["reverse_edge_retained"])
            self.assertGreaterEqual(min(a["prefix_gain_by_endpoint"]), -1e-12)

    def test_bootstrap_directions(self):
        for mode, panels in self.report.items():
            for name, panel in panels.items():
                n = panel["sources"]
                counts = np.random.default_rng([SEED, GROUPS.index(name)]).multinomial(n, np.full(n, 1/n), DRAWS)
                for k, pool in panel["pools"].items():
                    b = pool["brier"]
                    self.assertEqual(set(b), set(DIRECT if mode == "online" else ARMS))
                    self.assertGreaterEqual(b["random"]+1e-12, b["all_parents"])
                    for arm, row in pool["contrasts"].items():
                        gaps = np.array(row["by_source"])
                        self.assertAlmostEqual(row["mean"], gaps.mean())
                        self.assertAlmostEqual(row["mean"], b[arm]-b["pair"])
                        self.assertAlmostEqual(row["mean"], .5*(row["forward"]+row["reverse"]))
                        self.assertEqual(row["wins"], int((gaps > 0).sum()))
                        self.assertAlmostEqual(np.quantile(counts @ gaps/n, .05/12), row["lower"])
                        if mode == "frozen" and k == "52" and name in GROUPS[:3] and arm in PRIMARY:
                            ok = row["mean"] >= .001 and row["wins"] > n/2 and row["lower"] > 0
                            self.assertEqual(self.results["gates"][name][arm], ok)

    def test_source_weights(self):
        for panels in self.report.values():
            for size in map(str, POOLS):
                for arm in PRIMARY[:2]:
                    all_sources = {}
                    for p in ("test", "dev"):
                        panel = panels[p]
                        row = panel["pools"][size]["contrasts"][arm]["by_source"]
                        for service, value in zip(panel["services"], row, strict=True):
                            all_sources.setdefault(service, []).append(value)
                    for p in ("absent", "related"):
                        panel = panels[p]
                        ref = [np.mean(all_sources[s]) for s in panel["services"]]
                        actual = panel["pools"][size]["contrasts"][arm]["by_source"]
                        np.testing.assert_allclose(ref, actual, atol=1e-13)

    def test_pool_changes(self):
        for mode in self.report.values():
            for panel in mode.values():
                view = panel["pools"]
                for small, large in (("13", "26"), ("26", "52")):
                    a, b = view[small], view[large]
                    self.assertAlmostEqual(a["brier"]["local"], b["brier"]["local"])
                    self.assertAlmostEqual(a["brier"]["pair"]-b["brier"]["pair"], b["change"]["pair"]["mean"])
                    for k in ("random", "permuted", "cool_full"):
                        self.assertAlmostEqual(b["contrasts"][k]["mean"]-a["contrasts"][k]["mean"],
                                               b["change"][k]["mean"])
