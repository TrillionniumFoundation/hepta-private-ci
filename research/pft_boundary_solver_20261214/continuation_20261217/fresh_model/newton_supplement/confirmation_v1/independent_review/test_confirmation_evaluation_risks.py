"""Synthetic checks of evaluation identity, gates, accounting and source ordering."""
import ast
import copy
import pathlib
import sys
import unittest

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import evaluate_newton_confirmation as evaluation


def fixture():
    indices = [j * 511 // 15 for j in range(16)]
    audit = {"indices": indices, "main_batch_starts": [i // 16 * 16 for i in indices],
             "batch1_top1": [0] * 16, "batch16_top1": [0] * 16, "main_top1": [0] * 16,
             "batch1_vs_batch16_top1_changes": 0, "batch16_vs_main_top1_changes": 0,
             "batch1_vs_batch16_maximum_abs_logit_difference": 0.,
             "batch16_vs_main_maximum_abs_logit_difference": 0.}
    parent = {
        "adaptation": {"nll": 4., "top1_accuracy": .25, "logits_sha256": "a" * 64},
        "protection": {"nll": 5., "top1_accuracy": .25, "logits_sha256": "b" * 64,
                       "nll_increase": 0., "mean_kl_parent_to_candidate": 0., "top1_changes": 0},
        "generation": {"indices": list(range(32)), "generated_ids": [[1, 2] for _ in range(32)],
                       "maximum_tokens": 12, "eos_ids": []},
        "batch_audit": audit,
    }
    old = {"parent": copy.deepcopy(parent), "D": copy.deepcopy(parent)}
    old["D"]["adaptation"]["nll"] = 3.99
    current = {"parent": copy.deepcopy(parent), "N": copy.deepcopy(parent)}
    arrays = {}
    for role, length, nll in (("adaptation", 512, 4.), ("protection", 128, 5.)):
        arrays[role + "_labels"] = np.arange(length, dtype=np.int64)
        arrays[role + "_row_ids"] = np.arange(length, dtype=np.int64)
        arrays["parent_" + role + "_nll"] = np.full(length, nll)
        arrays["parent_" + role + "_top1"] = np.zeros(length, dtype=np.int64)
    return old, current, arrays, copy.deepcopy(arrays)


class EvaluationRiskChecks(unittest.TestCase):
    def test_parent_repeat_tolerance_and_exact_discrete_identities(self):
        old, current, prior, arrays = fixture()
        self.assertTrue(evaluation.parent_repeat(old, current, prior, arrays)["passed"])
        arrays["parent_adaptation_nll"][0] += .5e-6
        self.assertTrue(evaluation.parent_repeat(old, current, prior, arrays)["passed"])
        arrays["parent_adaptation_nll"][0] += 2e-6
        self.assertFalse(evaluation.parent_repeat(old, current, prior, arrays)["passed"])
        for kind in ("top1", "row_ids", "generated_ids", "batch_indices"):
            old, current, prior, arrays = fixture()
            if kind == "top1":
                arrays["parent_adaptation_top1"][0] = 1
            elif kind == "row_ids":
                arrays["protection_row_ids"][0] = 999
            elif kind == "generated_ids":
                current["parent"]["generation"]["generated_ids"][0] = [2, 1]
            else:
                current["parent"]["batch_audit"]["indices"][0] = 1
            self.assertFalse(evaluation.parent_repeat(old, current, prior, arrays)["passed"])
        old, current, prior, arrays = fixture()
        current["parent"]["adaptation"]["logits_sha256"] = "c" * 64
        repeat = evaluation.parent_repeat(old, current, prior, arrays)
        self.assertTrue(repeat["passed"])
        self.assertFalse(repeat["logits_hashes_identical_diagnostic"]["adaptation"])

    def test_cross_arm_effects_cover_all_batch_modes_and_reject_misalignment(self):
        old, current, _, _ = fixture()
        for mode in ("batch1", "batch16", "main"):
            old["D"]["batch_audit"][mode + "_top1"][0] = 1
            current["N"]["batch_audit"][mode + "_top1"][1] = 2
        effect = evaluation.cross_arm_batch_effects(old, current)
        self.assertTrue(effect["aligned_indices_and_main_batch_starts"])
        self.assertEqual(set(effect["modes"]), {"batch1", "batch16", "main"})
        for mode in effect["modes"].values():
            self.assertEqual(mode["D_vs_N_top1_changes"], 2)
            self.assertEqual(mode["D_change_count_from_parent"], 1)
            self.assertEqual(mode["N_change_count_from_parent"], 1)
            self.assertEqual(mode["change_mask_disagreements"], 2)
        current["N"]["batch_audit"]["indices"][0] = 1
        self.assertFalse(evaluation.cross_arm_batch_effects(old, current)["aligned_indices_and_main_batch_starts"])
        old, current, _, _ = fixture()
        current["N"]["batch_audit"]["batch1_top1"] = [0.] * 16
        self.assertFalse(evaluation.cross_arm_batch_effects(old, current)["aligned_indices_and_main_batch_starts"])

    def test_comparison_gate_closes_for_each_required_failure(self):
        old, current, _, _ = fixture()
        flags = ("all_nine_D_converged", "all_nine_N_training_converged",
                 "all_nine_N_confirmation_records_converged", "all_eighteen_D_N_cross_bounds_pass",
                 "all_N_candidate_oracle_counts_within_original_budget")
        selection = {key: True for key in flags}
        selection["chosen"] = {"N": "N_frozen"}
        original = {"chosen": {"D": "D_frozen"}}
        repeated = {"passed": True}
        aligned = {"aligned_indices_and_main_batch_starts": True}
        def gates(sel=selection, ori=original, res=current, prior=old, repeat=repeated, effect=aligned):
            return evaluation.comparison_gates(sel, ori, res, {"results": prior}, repeat, effect)
        self.assertTrue(all(gates().values()))
        for flag in flags:
            changed = copy.deepcopy(selection)
            changed[flag] = False
            self.assertFalse(all(gates(sel=changed).values()))
        self.assertFalse(all(gates(repeat={"passed": False}).values()))
        self.assertFalse(all(gates(effect={"aligned_indices_and_main_batch_starts": False}).values()))
        self.assertFalse(all(gates(effect=None).values()))
        changed = copy.deepcopy(selection)
        changed["chosen"]["N"] = "parent"
        self.assertFalse(all(gates(sel=changed).values()))
        changed = copy.deepcopy(current)
        changed["N"]["protection"]["top1_changes"] = 2
        self.assertFalse(all(gates(res=changed).values()))
        changed = copy.deepcopy(current)
        changed["N"]["adaptation"]["nll"] = 3.
        self.assertFalse(all(gates(res=changed).values()))


    def test_scientific_work_counts_full_maximum_and_early_eos(self):
        def workload(length):
            counts, results = {}, {}
            for method in ("parent", "N"):
                results[method] = {"generation": {"generated_ids": [[1] * length for _ in range(32)]}}
                work = {"adaptation_test": (32, 512, 65536), "protection_test": (8, 128, 16384),
                        "audit_batch1": (16, 16, 2048), "audit_batch16": (1, 16, 2048),
                        "generation": (32 * length, 32 * length, 32 * sum(range(128, 128 + length)))}
                for stage, values in work.items():
                    counts[method + "_" + stage] = dict(zip(("batches", "prompts", "input_token_visits"), values))
            return counts, results
        counts, results = workload(12)
        self.assertEqual(evaluation.validate_scientific_work(counts, results), 274560)
        counts, results = workload(1)
        self.assertEqual(evaluation.validate_scientific_work(counts, results), 180224)
        counts, results = workload(12)
        broken = copy.deepcopy(counts)
        del broken["N_audit_batch1"]
        with self.assertRaises(ValueError):
            evaluation.validate_scientific_work(broken, results)
        broken = copy.deepcopy(counts)
        broken["extra_unbudgeted_stage"] = dict(batches=1, prompts=1, input_token_visits=128)
        with self.assertRaises(ValueError):
            evaluation.validate_scientific_work(broken, results)
        broken = copy.deepcopy(counts)
        broken["N_adaptation_test"]["batches"] = 31
        with self.assertRaises(ValueError):
            evaluation.validate_scientific_work(broken, results)
        results["N"]["generation"]["generated_ids"][0] = [1] * 13
        with self.assertRaises(ValueError):
            evaluation.validate_scientific_work(counts, results)

    def test_source_order_keeps_start_before_test_and_old_results_after_predictions(self):
        tree = ast.parse((ROOT / "evaluate_newton_confirmation.py").read_text())
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run")
        calls = [node for node in ast.walk(run) if isinstance(node, ast.Call)]
        named = lambda name: [node for node in calls if isinstance(node.func, ast.Name) and node.func.id == name]
        selection = named("selection_context")[0]
        delta = named("frozen_newton_delta")[0]
        start = named("begin_then_load")[0]
        compare = named("read_original_comparison")[0]
        model = next(node for node in calls if isinstance(node.func, ast.Attribute) and node.func.attr == "load_model")
        saved = next(node for node in calls if isinstance(node.func, ast.Attribute)
                     and node.func.attr == "save_npz" and node.args
                     and any(isinstance(x, ast.Constant) and x.value == "PER_EXAMPLE_RESULTS.npz"
                             for x in ast.walk(node.args[0])))
        self.assertLess(selection.lineno, delta.lineno)
        self.assertLess(delta.lineno, start.lineno)
        self.assertLess(start.lineno, model.lineno)
        self.assertLess(saved.lineno, compare.lineno)
        self.assertEqual(start.args[-1].id, "load_tests")
        loader = next(node for node in run.body if isinstance(node, ast.FunctionDef) and node.name == "load_tests")
        all_splits = [node for node in calls if isinstance(node.func, ast.Attribute) and node.func.attr == "load_split"]
        self.assertEqual(len(all_splits), 1)
        self.assertTrue(loader.lineno < all_splits[0].lineno <= loader.end_lineno)


if __name__ == "__main__":
    unittest.main(verbosity=2)
