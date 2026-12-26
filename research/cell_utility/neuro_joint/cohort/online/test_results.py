"""Reproduce the aggregate checks without private local model arrays."""
import json
import unittest

import numpy as np

from .initial import HERE, PREVIOUS, program
from .paths import ARMS, EPS
from .scoring import DRAWS, GROUPS, SEED


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_text())
        cls.frozen = json.loads((HERE/"initial.json").read_text())
        cls.panels = cls.data["panels"]

    def test_signatures_and_static_scores(self):
        self.assertEqual(self.frozen["program"], program())
        self.assertEqual(self.data["program"], program())
        self.assertLessEqual(self.data["static_error"], EPS)
        self.assertEqual(self.data["path_count"], 15*32*2)
        prior = json.loads((PREVIOUS/"results.json").read_text())
        for key in ("test", "dev"):
            p = self.panels[key]
            for arm, old in (("static_no_group", "no_group"), ("static_selected", "sparse")):
                self.assertAlmostEqual(p["metrics"][arm]["brier"],
                                       prior["panels"][key]["metrics"][old]["brier"])
            self.assertAlmostEqual(p["adoption"]["active"],
                                   prior["panels"][key]["activation"]["sparse"]["coverage"])

    def test_disjoint_strata(self):
        a, b = self.panels["absent"], self.panels["related"]
        self.assertFalse(set(a["services"]) & set(b["services"]))
        self.assertEqual(sorted(a["services"]+b["services"]), list(range(13)))
        self.assertEqual((a["sources"], a["receivers"], a["texts"]), (6, 8, 1004))
        self.assertEqual((a["support_domain"], a["held_domain"]), (71, 579))
        self.assertEqual(a["texts"]+b["texts"], 1078+1197)
        self.assertEqual(a["steps"]+b["steps"], 8779+9302)
        self.assertEqual(b["texts"], b["held_domain"])
        self.assertEqual(self.frozen["candidate_pool"]["exact_exposure"], 0)

    def test_aggregate_service_weighting(self):
        for key in GROUPS[2:]:
            for arm in ARMS:
                values = {}
                for panel in GROUPS[:2]:
                    row = self.panels[panel]
                    for j, x in zip(row["services"], row["metrics"][arm]["by_source"], strict=True):
                        values.setdefault(j, []).append(x)
                layer = self.panels[key]
                expect = [np.mean(values[i]) for i in layer["services"]]
                np.testing.assert_allclose(layer["metrics"][arm]["by_source"], expect, atol=1e-14)

    def test_bootstrap_and_gates(self):
        for key in GROUPS:
            p = self.panels[key]
            n = p["sources"]
            counts = np.random.default_rng([SEED, GROUPS.index(key)]).multinomial(n, np.full(n, 1/n), DRAWS)
            self.assertEqual(set(ARMS), p["metrics"].keys())
            for arm, m in p["metrics"].items():
                gaps = np.array(m["by_source"])
                self.assertAlmostEqual(m["brier"]-p["metrics"]["adopt"]["brier"], m["gain"])
                self.assertAlmostEqual(np.quantile(counts @ gaps / n, .05/6), m["lower"])
                self.assertEqual((gaps > 0).sum(), m["wins"])
                if arm in self.data["gates"].get(key, {}):
                    self.assertEqual(self.data["gates"][key][arm],
                                     m["gain"] >= .001 and m["lower"] > 0 and m["wins"] > n/2)

    def test_prefix_inequalities(self):
        for p in self.panels.values():
            r = p["regret"]
            self.assertGreaterEqual(min(r["min_slack"], r["min_all_slack"]), -EPS)
            for key, constant in (("no_group", 4/3), ("all_vs_no_group", 4/3), ("selected", 8),
                                  ("best_fixed", 8), ("all_vs_best", 52)):
                self.assertLessEqual(r[key]["worst_prefix"], np.log(constant)/2 + EPS)
                self.assertLessEqual(r[key]["mean_terminal"], r[key]["worst_terminal"] + EPS)
                self.assertLessEqual(r[key]["worst_terminal"], r[key]["worst_prefix"] + EPS)
            self.assertGreaterEqual(r["best_switch"]["worst_prefix"]+EPS, r["best_fixed"]["worst_prefix"])
            a = p["adoption"]
            self.assertLessEqual(a["raised"]+a["lowered"], a["active"] + EPS)
            self.assertLessEqual(a["active_mass"], a["mean_mass"] + EPS)
            self.assertAlmostEqual(a["mean_mass"] - a["active_mass"], .1875*(1-a["active"]))
