"""Cross-check aggregate panels without storing or reading individual predictions."""
import json
from pathlib import Path
import unittest

import numpy as np

from .accounting import UPSTREAM
from .select_at import measure
from .thresholds import analyze


class TestPanel(unittest.TestCase):
    def test_query_matches_sweep_samples(self):
        y = np.array([1, 0, 1, 1, 0])
        ids = np.array([1, 1, 2, 3, 3])
        rng = np.random.default_rng(444)
        scores = {k: rng.uniform(size=(3, 5)) for k in ("baseline", "mixed", "matched")}
        groups = {"first": np.array([False, True, False, False])}
        full = analyze(y, ids, scores, groups)
        for t in (.1, .25, .5, .75, .9):
            direct = measure(t)(y, ids, scores, groups)
            for ref in ("baseline", "matched"):
                for k, curve in full["policies"][ref].items():
                    self.assertEqual(direct["overall"][ref][k], curve["fixed"][str(t)])
                if t == .5:
                    self.assertEqual(direct["groups"]["first"][ref]["replace"],
                                     full["groups"]["first"][ref]["half"])

    def test_partitions_and_integrals(self):
        raw = json.loads(Path(__file__).with_name("thresholds.json").read_text())
        self.assertLess(raw["checks"]["online_brier_error"], 1e-12)
        self.assertLess(raw["checks"]["test_brier_error"], 1e-12)
        for name in ("online", "test", "dev"):
            rows = raw[name]
            groups = rows["groups"]
            n = rows["dialogues"]
            expected = {"online": 7178, "test": 4201, "dev": 2482}
            self.assertEqual(n, expected[name])
            for ref in ("baseline", "matched"):
                base = rows["policies"][ref]["replace"]
                total = base["dialogues"]["brier_sum_gain"]
                self.assertAlmostEqual(total, n * (rows["brier"][ref] - rows["brier"]["mixed"]))
                partitions = [["single", "multi"], ["multi"] + [k for k in groups if k.startswith("single/")],
                              [k for k in groups if k.startswith(("schema/", "source/"))]]
                for keys in partitions:
                    self.assertEqual(sum(groups[k]["dialogues"] for k in keys), n)
                    values = [groups[k][ref] for k in keys]
                    self.assertAlmostEqual(sum(v["brier_sum_gain"] for v in values), total)
                    self.assertAlmostEqual(sum(v["half"]["gain"] for v in values),
                                           base["fixed"]["0.5"]["gain"])
                    self.assertLessEqual(sum(v["worst"]["gain"] for v in values),
                                         base["dialogues"]["worst"]["gain"] + 1e-10)
                for curve in rows["policies"][ref].values():
                    for unit in ("dialogues", "steps"):
                        check = curve[unit]
                        self.assertAlmostEqual(check["helped_width"] + check["hurt_width"] + check["tied_width"], 1)
                        self.assertLess(check["identity_error"], 1e-9)
                    self.assertAlmostEqual(curve["dialogues"]["brier_sum_gain"], curve["brier_selection"]["sum_gain"])
                    self.assertAlmostEqual(curve["fixed"]["0.5"]["gain"], curve["half_selection"]["sum_gain"])
                    for t in curve["fixed"].values():
                        self.assertLessEqual(curve["dialogues"]["worst"]["gain"], t["gain"] + 1e-10)
                        self.assertGreaterEqual(curve["dialogues"]["best"]["gain"], t["gain"] - 1e-10)

    def test_dev_overlap_and_credit_reference(self):
        raw = json.loads(Path(__file__).with_name("thresholds.json").read_text())
        prior = json.loads((UPSTREAM.parent/"source_credit/results.json").read_text())
        self.assertEqual(raw["dev_coverage"], prior["extra"])
        self.assertEqual(raw["dev_coverage"]["overlap"], 0)
        scores = raw["dev"]["brier"]
        self.assertAlmostEqual(scores["baseline"] - scores["mixed"], prior["dev"]["overall"]["utility"], places=12)
