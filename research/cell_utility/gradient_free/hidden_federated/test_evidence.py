from hashlib import sha256
import json
import unittest

import numpy as np

import hybrid as h
from . import server, study, wire


class FederatedReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"results.json").read_bytes())
        cls.prior = json.loads((study.HISTORY/"results.json").read_bytes())

    def test_hashes_and_base_scores(self):
        for f, digest in self.data["sources"].items():
            self.assertEqual(sha256((study.HERE/f).read_bytes()).hexdigest(), digest)
        self.assertTrue(all(t["num_threads"] == 1 for t in self.data["threads"]))
        for tag, panel in self.data["panels"].items():
            history = self.prior["results"][tag]["filtered"]
            self.assertEqual(panel["rows"], history["rows"])
            for name in ("bp", "projection"):
                self.assertEqual(panel["scores"][name]["macro"], history["scores"][name]["macro"])
            for pair in panel["comparisons"].values():
                self.assertEqual(sum(pair["different_by_seed"]), pair["total"])
            for item in panel["scores"].values():
                self.assertAlmostEqual(np.mean(item["by_seed"]), item["macro"])
                self.assertAlmostEqual(item["macro"]-panel["scores"]["bp"]["macro"], item["delta_bp"])

    def test_all_layers_and_order(self):
        for seed in h.SEEDS:
            row = self.data["records"][str(seed)]
            self.assertEqual(row["order"], np.random.default_rng(16100+seed).permutation(study.METHODS).tolist())
            self.assertEqual(row["withdraw"]["remaining"], 6076-128)
            for method, steps, field, number in (("projection", 49, "readout_max_by_candidate", 12),
                                                  ("sync_bp", 120, "readout_max_by_step", 120)):
                checks = row[method]
                self.assertEqual(len(checks["hidden_max_by_step"]), steps)
                self.assertEqual(len(checks[field]), number)
                self.assertEqual(max(checks["hidden_max_by_step"]), checks["max_hidden"])
                self.assertEqual(max(checks[field]), checks["max_readout"])
                gate = (max(checks["max_hidden"], checks["max_readout"]) < 1e-7
                        and max(checks.get("max_surrogate", 0.), checks["max_objective"]) < 1e-9
                        and checks.get("same_selection", True))
                self.assertEqual(checks["passed"], gate)

    def test_all_payloads_and_combined_decision(self):
        layout = self.data
        self.assertEqual(layout["setup"]["initial"], dict(up=4*wire.HEAD.size, exchanges=1,
                         down=4*(wire.HEAD.size+wire.SHAPE.size)+layout["rows"]*(1+8*97)))
        for entry in layout["records"].values():
            for tag, stats in entry["stats"].items():
                self.assertEqual(stats["traffic"], server.budget(tag, 6076, 4))
        self.assertEqual(layout["summary"], study.summary(layout["records"], layout["panels"]))

    def test_published_exact_gates_and_crossovers(self):
        self.assertTrue(self.data["summary"]["exact_checks"])
        for row in self.data["records"].values():
            self.assertEqual(row["stats"]["projection"]["selected"], row["stats"]["full"]["selected"])
            self.assertEqual(row["stats"]["full"]["surrogate_increases"], 0)
            self.assertGreater(row["withdraw"]["changed"], 0)
        frame = 4*2*(12+8*(97*48+49*10))
        methods = self.data["summary"]["methods"]
        self.assertEqual(frame*120, methods["sync_bp"]["bytes"])
        for name, lower in (("full", 46), ("short", 9), ("sparse", 7)):
            self.assertLess(frame*lower, methods[name]["bytes"])
            self.assertLess(methods[name]["bytes"], frame*(lower+1))

    def test_recheck_commitment(self):
        from . import recheck
        repeated = json.loads((study.HERE/"recheck.json").read_bytes())
        self.assertEqual(repeated["shared_sha256"], recheck.digest(self.data))
        elapsed = repeated["resources"]
        for method, median in elapsed["summary"]["methods"].items():
            times = [r["stats"][method]["model_ms"] for r in elapsed["records"].values()]
            self.assertEqual(median["model_ms"], np.median(times))
