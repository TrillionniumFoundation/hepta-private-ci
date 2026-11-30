"""Manufactured DAGs through the original pinned evaluate/validate functions."""
import copy
import hashlib
import importlib.util
import os
from pathlib import Path
import sys
import unittest
import numpy as np
import score_decomposition as core

REF = Path(os.environ.get("WSP_CONTROL_REFERENCES", "reference"))
PINS = {"vendor/value_graph.py": "a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118",
        "vendor/data_contract.py": "d88e9439ca93eb2aa0c222ea8ecbb33b4599d548c9e4bffa5076614ba06994a5",
        "exact/exact_dag_certificate.py": "defdc3ecd39c47121f5b258005bbe462ba1400b7b7dd94b9ea2c15dd3ff59458"}
for name, expected in PINS.items():
    assert hashlib.sha256((REF / name).read_bytes()).hexdigest() == expected, name
sys.path[:0] = [str(REF / "vendor"), str(REF / "exact")]
import value_graph as vg
import exact_dag_certificate as exact


def fixture():
    graph = dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=[dict(tick=0), dict(tick=1)], order=[0, 1], initial=0,
        masks=[[True, True, False, False, True, True], [True, False, False, False, True, True]],
        edges=[[[[1.0, 1, .1]], [], []], [[], [], []]],
        terminal=[[0, 0, 0, 0, -.6, .6], [0, 0, 0, 0, -.8, .8]],
        qstar=[[0, .7, 0, 0, -.6, .6], [0, 0, 0, 0, -.8, .8]],
        optimal_values=[.7, .8], posterior=[.8, .9])
    keep = np.array([[0, .5, 0, 0, .75, -.75], [0, 0, 0, 0, .5, -.5]])
    full = np.array([[0, .5, 0, 0, -.25, .25], [0, 0, 0, 0, -.875, .875]])
    return graph, keep, full


def saved(graph, keep, full):
    result = {}
    for name, scores in (("KEEP", keep), ("FULL", full)):
        report, detail = vg.evaluate(graph, scores)
        result[name] = dict(report=report, actions=detail["actions"].astype("i1"),
                            occupancy=detail["occupancy"])
    return result


class Controls(unittest.TestCase):
    def test_real_evaluator_factorial_and_exact_structure(self):
        g, k, f = fixture()
        old = saved(g, k, f)
        kbytes, fbytes = k.tobytes(), f.tobytes()
        work, prefix = {}, {}
        result, arrays = core.evaluate(g, k, f, old, vg, exact, work, prefix, lambda: None)
        self.assertAlmostEqual(result["reports"]["SIGN"]["utility"], .6)
        self.assertAlmostEqual(result["reports"]["CONF"]["utility"], -.9)
        self.assertTrue(result["certificate"]["full_terminal_winner_matches_graph_everywhere"])
        self.assertTrue(all(x["exact_stored_graph_weak_nondecrease"] for x in result["certificate"]["pairs"].values()))
        self.assertLess(result["utility_contrasts"]["CONF-KEEP"], 0)
        self.assertEqual(work, dict(saved_reports_reused=2, exact_graph_validation_calls_attempted=1,
            exact_graph_validation_calls_completed=1, structural_certificate_states=2,
            policy_evaluate_calls_attempted=2, policy_DP_occupancy_pairs_completed=2))
        self.assertEqual((k.tobytes(), f.tobytes()), (kbytes, fbytes))
        self.assertEqual(set(arrays), {"SIGN", "CONF"})

    def test_stop_q_ties_signed_zero_and_subnormal_words(self):
        tiny = float.fromhex("0x0.0000000000001p-1022")
        k = np.array([[0, -.0, -1, -1, .0, -.0], [0, .5, -1, -1, .5, -.5],
                      [0, -1, -1, -1, tiny, -tiny]])
        f = k.copy(); f[:, 4:] = f[:, [5, 4]]
        arrays, chosen = core.transform(k, f, np.ones((3, 6), dtype=bool))
        self.assertEqual(chosen["SIGN"].tolist(), [0, 1, 5])
        self.assertEqual(chosen["CONF"].tolist(), [0, 1, 4])
        self.assertEqual(arrays["SIGN"][2, 4:].tobytes(), k[2, [5, 4]].tobytes())
        self.assertEqual(arrays["SIGN"][0].tobytes(), k[0].tobytes())

    def test_wrong_bank_direction_retains_counterexample_without_theorem(self):
        g, k, f = fixture(); f[:, 4:] = f[:, [5, 4]]
        result, _ = core.evaluate(g, k, f, saved(g, k, f), vg, exact, {}, {}, lambda: None)
        self.assertEqual(result["certificate"]["terminal_winner_mismatch_indices"], [0, 1])
        self.assertTrue(result["whole_world_complete"])
        self.assertFalse(any(x["exact_stored_graph_weak_nondecrease"] for x in result["certificate"]["pairs"].values()))

    def test_saved_identity_or_q_change_rejected_before_new_dp(self):
        for kind in ("action", "occupancy", "q"):
            g, k, f = fixture(); old = saved(g, k, f); before = dict(vg.WORK)
            if kind == "action": old["KEEP"]["actions"][0] = 5
            elif kind == "occupancy": old["KEEP"]["occupancy"][1] = .5
            else: f[0, 1] = .5000000000000001
            with self.assertRaises(ValueError):
                core.evaluate(g, k, f, old, vg, exact, {}, {}, lambda: None)
            self.assertEqual(vg.WORK, before)

    def test_negative_edge_rejected_by_original_validator_before_new_dp(self):
        g, k, f = fixture(); old = saved(g, k, f); before = dict(vg.WORK)
        g["edges"][0][0][0][0] = -1.0
        with self.assertRaises(ValueError):
            core.evaluate(g, k, f, old, vg, exact, {}, {}, lambda: None)
        self.assertEqual(vg.WORK, before)

    def test_completed_prefix_survives_budget_failure(self):
        g, k, f = fixture(); old = saved(g, k, f); work, prefix = {}, {}
        def budget():
            if "SIGN" in prefix: raise TimeoutError("manufactured post-first-call cap")
        with self.assertRaises(TimeoutError):
            core.evaluate(g, k, f, old, vg, exact, work, prefix, budget)
        self.assertEqual(work["policy_DP_occupancy_pairs_completed"], 1)
        self.assertEqual(set(prefix), {"certificate", "SIGN"})


if __name__ == "__main__":
    unittest.main()
