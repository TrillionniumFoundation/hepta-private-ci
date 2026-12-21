"""Source/protocol integration checks; no model or scientific archive is opened."""
import ast
import copy
import json
from pathlib import Path
import unittest
from unittest import mock
import registration

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent / "path_probability_actual_v2"

def functions(text):
    return {node.name: node for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}

def calls(node, attribute):
    return [item for item in ast.walk(node) if isinstance(item, ast.Call)
            and isinstance(item.func, ast.Attribute) and item.func.attr == attribute]

def structure(node):
    return ast.dump(node, include_attributes=False)

class FreshDesignIntegration(unittest.TestCase):
    def setUp(self):
        self.old = json.loads((PARENT / "PROTOCOL.json").read_text())
        self.new = json.loads((ROOT / "PROTOCOL.json").read_text())
        self.freeze = json.loads((ROOT / "SOURCE_FREEZE.json").read_text())
        self.before = functions((PARENT / "run_model_experiment.py").read_text())
        self.after = functions((ROOT / "run_model_experiment.py").read_text())

    def test_original_solver_options_and_actual_gates_are_unchanged(self):
        allowed = {"schema", "id", "status", "design", "solver_rejection", "actual_teacher",
                   "scope", "cost_separation", "fresh_feature_development"}
        self.assertEqual(set(self.new) - set(self.old), {"fresh_feature_development"})
        for key in self.old:
            if key not in allowed:
                self.assertEqual(self.old[key], self.new[key], key)
        self.assertEqual(self.new["solver_options"], self.old["solver_options"])
        self.assertEqual(self.new["rho"], .95)
        self.assertEqual(self.new["resource_limit"], self.old["resource_limit"])

    def test_declared_exposed_development_preserves_all_three_failures(self):
        item = self.new["fresh_feature_development"]
        self.assertNotEqual(self.new["id"], self.old["id"])
        self.assertEqual(item["parent_protocol_id"], self.old["id"])
        self.assertEqual(item["parent_source_commit"], "ba3b1a950f57b5492c7f62411a1577c8acb18e7b")
        self.assertFalse(item["independent_confirmation_sample"])
        self.assertEqual(item["probability_buffer"], 0.0)
        self.assertEqual(item["fresh_feature_acquisition_retries"], 0)
        self.assertFalse(item["old_archived_features_used_for_fitting"])
        self.assertFalse(item["observation_panel_used_for_fit_or_selection"])
        self.assertEqual([x["case_id"] for x in item["prior_V2_records"]], list(registration.CASE_IDS))
        self.assertEqual([x["scientific_success"] for x in item["prior_V2_records"]], [False] * 3)
        self.assertTrue(all(x["process_complete"] for x in item["prior_V2_records"]))

    def test_input_model_and_upstream_solver_identities_are_unchanged(self):
        old = json.loads((PARENT / "SOURCE_FREEZE.json").read_text())
        self.assertEqual(self.freeze["input_files"], old["input_files"])
        self.assertEqual(self.freeze["model"], old["model"])
        self.assertEqual(len(self.freeze["input_files"]), 18)
        self.assertEqual(len(self.freeze["model"]), 6)
        self.assertEqual(len(self.freeze["files"]), 22)
        for name, expected in old["files"].items():
            if name.startswith("../"):
                self.assertEqual(self.freeze["files"][name], expected, name)

    def test_all_twenty_two_sources_and_parent_review_references_match(self):
        for name, expected in self.freeze["files"].items():
            self.assertEqual(registration.digest(ROOT / name), expected, name)
        for name in ("PROTOCOL.json", "run_model_experiment.py", "SOURCE_FREEZE.json"):
            self.assertIn("../path_probability_actual_v2/" + name, self.freeze["files"])

    def test_registration_helpers_and_process_supervisor_are_byte_identical(self):
        for name in ("registration.py", "runner_helpers.py", "execute_registered.py"):
            self.assertEqual((ROOT / name).read_bytes(), (PARENT / name).read_bytes(), name)

    def test_only_main_and_actual_arm_function_bodies_change(self):
        self.assertEqual(set(self.before), set(self.after))
        for name in self.before:
            if name not in {"main", "run_actual_arm"}:
                self.assertEqual(structure(self.before[name]), structure(self.after[name]), name)

    def test_model_loading_snapshot_and_features_precede_solver(self):
        main = self.after["main"]
        load = calls(main, "from_pretrained")
        snapshot = calls(main, "snapshot_all")
        target = calls(main, "teacher")
        protection = calls(main, "panel")
        solver = calls(main, "solve_probability_floor")
        self.assertEqual([len(x) for x in [load, snapshot, target, protection, solver]], [1] * 5)
        self.assertLess(load[0].lineno, snapshot[0].lineno)
        self.assertLess(snapshot[0].lineno, target[0].lineno)
        self.assertLess(target[0].lineno, solver[0].lineno)
        self.assertLess(snapshot[0].lineno, protection[0].lineno)
        self.assertLess(protection[0].lineno, solver[0].lineno)
        self.assertEqual(structure(load[0]), structure(calls(self.before["main"], "from_pretrained")[0]))
        self.assertEqual(structure(solver[0]), structure(calls(self.before["main"], "solve_probability_floor")[0]))

    def test_main_does_not_forward_the_observation_panel_or_change_precision_mode(self):
        main = self.after["main"]
        for node in ast.walk(main):
            if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == "inputs":
                if isinstance(node.slice, ast.Constant):
                    self.assertNotIn(node.slice.value, ("holdout_contexts", "holdout_labels"))
        self.assertFalse(calls(main, "set_float32_matmul_precision"))
        self.assertFalse(calls(main, "autocast"))
        for name in ("set_num_threads", "set_num_interop_threads", "use_deterministic_algorithms", "requires_grad_"):
            self.assertEqual([structure(x) for x in calls(main, name)],
                             [structure(x) for x in calls(self.before["main"], name)], name)
        self.assertFalse(self.new["fresh_feature_development"]["precision_mode_changes"])

    def test_f32_installation_and_original_actual_metric_calls_are_preserved(self):
        before, after = self.before["run_actual_arm"], self.after["run_actual_arm"]
        for name in ("installation_arrays", "index_copy_", "path_metrics", "panel_metrics",
                     "verify_head_words", "readonly_model_digest", "restore_all", "greedy"):
            self.assertEqual([structure(x) for x in calls(before, name)],
                             [structure(x) for x in calls(after, name)], name)
        self.assertTrue(self.new["fresh_feature_development"]["design_vs_independent_parent_teacher_and_protection_exact_equality_required"])
        self.assertTrue(self.new["fresh_feature_development"]["candidate_vs_independent_parent_teacher_and_protection_exact_equality_required"])

    def test_full_freeze_preflight_counts_sources_inputs_and_model_with_mock_bytes(self):
        source, model = Path("/synthetic/source"), Path("/synthetic/model")
        expected = {}
        for section, base in [("files", source), ("input_files", source), ("model", model)]:
            expected.update({str((base/name).resolve()): value for name, value in self.freeze[section].items()})
        with mock.patch.object(registration, "digest", side_effect=lambda path: expected[str(Path(path).resolve())]) as digest:
            registration.validate_freeze(source, model, self.freeze, self.new)
            self.assertEqual(digest.call_count, 22 + 18 + 6)

    def test_missing_or_changed_solver_dependency_is_rejected_before_reads(self):
        key = "../path_probability_floor/v2/newton_cg_refinement.py"
        for mode in ("missing", "changed"):
            value = copy.deepcopy(self.freeze)
            if mode == "missing":
                del value["files"][key]
            else:
                value["files"][key] = "0" * 64
            with mock.patch.object(registration, "digest", side_effect=AssertionError("unexpected read")) as digest:
                with self.assertRaises(ValueError):
                    registration.validate_freeze(Path("/synthetic/source"), Path("/synthetic/model"), value, self.new)
                digest.assert_not_called()

if __name__ == "__main__":
    unittest.main(verbosity=2)
