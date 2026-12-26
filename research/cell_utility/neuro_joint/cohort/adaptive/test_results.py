"""Audit the published aggregate checks without access to the private coefficient files."""
import json
import unittest

import numpy as np

from .initial import HERE, PREVIOUS, program
from .paths import ARMS, EPS, INNER, OUTER, REDUCED
from .scoring import CONTRASTS, DRAWS, PANELS, PRIMARY, SEED


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((HERE/"results.json").read_text())
        cls.start = json.loads((HERE/"initial.json").read_text())
        cls.old = json.loads((PREVIOUS/"results.json").read_text())

    def test_sources(self):
        self.assertEqual(self.start["program"], self.report["program"])
        self.assertEqual(self.start["program"], program())
        self.assertEqual(self.start["source"], self.old["archive"])
        self.assertEqual(self.report["draws"], DRAWS)
        for key, value in (("inner", INNER), ("outer", OUTER), ("reduced", REDUCED)):
            self.assertEqual(self.start[key], value.tolist())
        self.assertLess(self.report["old_error"], EPS)
        for reg, bundle in self.report["panels"].items():
            for k, view in bundle.items():
                before = self.old["panels"][k]
                self.assertEqual(before["services"], view["services"])
                for name in ARMS[:5]:
                    self.assertAlmostEqual(before["stages"]["online"]["brier"][reg][name],
                                           view["brier"][name])

    def test_decomposition(self):
        for bundle in self.report["panels"].values():
            for p in bundle.values():
                c = p["comparisons"]
                for name, (base, target) in CONTRASTS.items():
                    self.assertAlmostEqual(c[name]["gain"], p["brier"][base]-p["brier"][target])
                    self.assertAlmostEqual(np.mean(c[name]["by_source"]), c[name]["gain"])
                for stage in ("gain", "first8", "first16"):
                    self.assertAlmostEqual(c["organized_local"][stage], sum(c[x][stage] for x in
                                           ("shared", "cooling", "simple_cool64", "organized_simple")))

    def test_paired_sources(self):
        for bundle in self.report["panels"].values():
            for name in CONTRASTS:
                orig = {}
                for panel in ("test", "dev"):
                    p = bundle[panel]
                    gaps = p["comparisons"][name]["by_source"]
                    for service, value in zip(p["services"], gaps, strict=True):
                        orig.setdefault(service, []).append(value)
                for layer in ("absent", "related"):
                    p = bundle[layer]
                    lhs = p["comparisons"][name]["by_source"]
                    rhs = [np.mean(orig[s]) for s in p["services"]]
                    np.testing.assert_allclose(lhs, rhs, atol=1e-13)

    def test_resampling(self):
        for reg, bundle in self.report["panels"].items():
            for key, panel in bundle.items():
                n = panel["sources"]
                counts = np.random.default_rng([SEED, PANELS.index(key)]).multinomial(n, np.full(n, 1/n), DRAWS)
                for name, m in panel["comparisons"].items():
                    v = np.array(m["by_source"])
                    self.assertEqual(m["wins"], (v > 0).sum())
                    self.assertAlmostEqual(np.quantile(counts @ v/n, .05/12), m["lower"])
                    if reg == "0.5" and key in PANELS[:3] and name in PRIMARY:
                        passed = m["gain"] >= .001 and m["wins"] > n/2 and m["lower"] > 0
                        self.assertEqual(self.report["gates"][key][name], passed)

    def test_prefix_and_grid_bounds(self):
        for bundle in self.report["panels"].values():
            for p in bundle.values():
                r = p["regret"]
                self.assertGreaterEqual(min(r["min_slack"]), -EPS)
                self.assertLessEqual(r["max_rounding"], 379/1024+EPS)
                for name, value in (("simple_local", 8/3), ("simple_global", 8/3), ("simple_cool64", 8),
                                    ("organized_simple", 2), ("organized_local", 16/3),
                                    ("simple_oracle", 496), ("organized_oracle", 496*8),
                                    ("reduced_oracle", 496*4)):
                    cap = .5*np.log(value) + (r["max_rounding"] if name.endswith("oracle") else 0)
                    self.assertLessEqual(r["worst_prefix"][name], cap+EPS)
                    self.assertLessEqual(r["mean_terminal"][name], r["worst_prefix"][name]+EPS)

    def test_starting_weights(self):
        for bundle in self.report["panels"].values():
            for p in bundle.values():
                first = p["weights"]["first"]
                self.assertAlmostEqual(first["full_global"], .375)
                self.assertAlmostEqual(first["local_path"], .375)
                for prefix in p["weights"].values():
                    self.assertAlmostEqual(sum(v for k, v in prefix.items() if k.startswith("outer_")), 1.)
                    self.assertTrue(all(0 <= x <= 1 for x in prefix.values()))
