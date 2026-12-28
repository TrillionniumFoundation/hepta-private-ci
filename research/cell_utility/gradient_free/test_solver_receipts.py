"""Verify the two independent runs and their numerical-budget claims."""
import json
import math
from pathlib import Path
import unittest

ROOT = Path(__file__).parent


def load(stem):
    return json.loads((ROOT/(stem+"_results.json")).read_bytes())


class SolverReceipts(unittest.TestCase):
    def test_replay_unchanged_within_address_limit(self):
        original = load("sparse_full")
        main, gap = load("dual_check"), load("dual_gap")
        for trial in (main, gap):
            self.assertEqual(trial["as_limit"], 3*1024**3)
            self.assertLess(trial["process_peak_kib"]*1024, trial["as_limit"])
        self.assertTrue(all(t["num_threads"] == 1 for t in main["threads"]))
        for tag, result in main["results"].items():
            previous = original["results"][tag]["full"]
            for key in ("classes", "exits", "steps"):
                self.assertEqual(result["lsqr"][key], previous[key])
            self.assertEqual(result["lsqr"]["steps"], [256]*120)
            ref = result["reference"]
            self.assertTrue(ref["in_place"])
            self.assertLess(max(ref["dual"], ref["primal"]), 1e-8)
            self.assertEqual(ref["gram_bytes"], 12000**2*8)
            self.assertAlmostEqual(result["lsqr"]["objective"]-ref["objective"],
                                   result["comparison"]["objective_gap"])

    def test_sum_gap_and_decisions_from_independent_runs(self):
        main, gap = load("dual_check"), load("dual_gap")
        for tag, values in gap["results"].items():
            result = main["results"][tag]
            for norm in ("normal_ref", "normal_capped", "train_term", "penalty_term"):
                self.assertTrue(math.isfinite(values[norm]))
                self.assertGreaterEqual(values[norm], 0.)
            self.assertAlmostEqual(values["train_term"]+values["penalty_term"],
                                   result["comparison"]["objective_gap"], places=12)
            self.assertAlmostEqual(values["capped"]-values["reference"],
                                   values["train_term"]+values["penalty_term"]+values["cross_term"],
                                   places=12)
            self.assertEqual(values["wrong"], 0)
            self.assertEqual(values["changed"], result["comparison"]["changed"])
            self.assertEqual(values["changed"] == 0, result["comparison"]["decisions_equal"])
            self.assertLessEqual(values["changed"]+values["comparison_protected"], values["test_rows"])
            self.assertAlmostEqual(values["normal_ref"]/values["rhs_norm"],
                                   result["reference"]["primal"], places=13)
