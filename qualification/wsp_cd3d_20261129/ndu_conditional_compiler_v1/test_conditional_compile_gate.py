"""New compilation-gate controls only; old seven P4 tests are not rerun.

This file has been authored but not executed in the authoring session.
All inputs are analytic finite laws, not model checkpoint or held-out labels.
"""
import copy
import hashlib
import json
import sys
import types
import unittest
from pathlib import Path

# Isolated-mode loading executes the complete pinned source bytes already read.
source_path = Path(__file__).with_name("conditional_compile_gate.py")
source_bytes = source_path.read_bytes()
if (len(source_bytes) != 13083 or hashlib.sha256(source_bytes).hexdigest()
        != "a5004b35fd2ca35935828a9d010dabf49d1bfefa9b73efe0524c2f604be307f5"):
    raise RuntimeError("exact analyzer source identity differs")
module = types.ModuleType("conditional_compile_gate")
module.__file__ = str(source_path)
sys.modules[module.__name__] = module
exec(compile(source_bytes, str(source_path), "exec"), module.__dict__)
from conditional_compile_gate import Denied, analyze, run_bytes


def fixture(n, drivers, targets, cells=None):
    return {
        "schema": "hepta.ndu.conditional_compile_input.v1",
        "probabilities": [str(1) + "/" + str(n)] * n,
        "increments": drivers,
        "next_utilities": targets,
        "next_observation_cells": list(range(n)) if cells is None else cells,
    }


class ConditionalCompilationTests(unittest.TestCase):
    def test_one_target_complete_does_not_mean_every_atomic_target(self):
        r = analyze(fixture(3, [[0], [1], [2]], [[7], [10], [13]]))
        self.assertEqual(r["status"], "COMPILED_FORMAL_CONDITIONAL_COEFFICIENTS")
        self.assertEqual(r["coefficient_driver_by_utility"], [["3"]])
        self.assertEqual(r["driver_rank"], 1)
        self.assertEqual(r["target_residual_rank"], 0)
        self.assertEqual(r["universal_atomic_dimension_deficit"], 1)
        self.assertFalse(r["universal_atomic_complete"])

    def test_multiple_targets_share_one_required_residual_coordinate(self):
        r = analyze(fixture(3, [[0], [1], [2]],
                            [[0, 0, 0], [1, 1, 5], [2, 4, 14]]))
        self.assertEqual(r["status"], "REQUIRES_DECLARED_OBSERVABLE_DRIVER_EXTENSION")
        self.assertEqual(r["target_residual_rank"], 1)
        self.assertEqual(r["unrestricted_target_extension_dimension"], 1)
        self.assertEqual(r["coefficient_driver_by_utility"], [["1", "2", "7"]])
        self.assertEqual(r["residual_basis_target_columns"], [1])
        self.assertEqual(r["mathematical_residual_basis"],
                         [["1/3"], ["-2/3"], ["1/3"]])
        self.assertFalse(r["basis_is_admitted_runtime_driver"])

    def test_hidden_target_cannot_be_repaired_by_observable_extension(self):
        r = analyze(fixture(4, [[0], [0], [1], [1]],
                            [[0], [1], [2], [2]], [0, 0, 1, 1]))
        self.assertEqual(r["status"], "REQUIRES_DIFFERENT_FILTRATION_OR_TARGET")
        self.assertTrue(r["universal_observable_complete"])
        self.assertEqual(r["nonobservable_target_witnesses"],
                         [{"column": 0, "cell": 0, "atoms": [0, 1],
                           "values": ["0", "1"]}])
        self.assertNotIn("coefficient_driver_by_utility", r)

    def test_unobservable_existing_driver_is_rejected(self):
        r = analyze(fixture(3, [[0], [1], [2]],
                            [[0], [0], [1]], [0, 0, 1]))
        self.assertEqual(r["status"], "DENY_NONADAPTED_DRIVER")
        self.assertEqual(r["nonobservable_driver_witnesses"][0]["atoms"], [0, 1])
        self.assertNotIn("universal_observable_complete", r)

    def test_observable_completeness_does_not_imply_atomic_completeness(self):
        r = analyze(fixture(4, [[0], [0], [1], [1]],
                            [[2], [2], [5], [5]], [0, 0, 1, 1]))
        self.assertEqual(r["status"], "COMPILED_FORMAL_CONDITIONAL_COEFFICIENTS")
        self.assertEqual(r["coefficient_driver_by_utility"], [["3"]])
        self.assertTrue(r["universal_observable_complete"])
        self.assertFalse(r["universal_atomic_complete"])
        self.assertEqual(r["universal_atomic_dimension_deficit"], 2)

    def test_minimum_extension_cannot_silently_raise_four_driver_limit(self):
        drivers = [[int(i == j) for j in range(4)] for i in range(6)]
        targets = [[int(i == 4)] for i in range(6)]
        r = analyze(fixture(6, drivers, targets))
        self.assertEqual(r["status"], "REQUIRES_NEW_DRIVER_DIMENSION_PROFILE")
        self.assertEqual(r["driver_rank"], 4)
        self.assertEqual(r["target_residual_rank"], 1)
        self.assertNotIn("mathematical_residual_basis", r)

    def test_singular_profile_does_not_silently_use_pseudoinverse(self):
        r = analyze(fixture(3, [[0, 0], [1, 2], [2, 4]], [[0], [3], [6]]))
        self.assertEqual(r["unrestricted_target_extension_dimension"], 0)
        self.assertEqual(r["status"], "DENY_SINGULAR_CURRENT_PROFILE")
        self.assertNotIn("coefficient_driver_by_utility", r)

    def test_formal_coefficient_pass_never_authorizes_a_real_weight_edit(self):
        r = analyze(fixture(3, [[0], [1], [2]], [[0], [1], [2]]))
        self.assertFalse(r["source_law_and_observer_verified"])
        self.assertFalse(r["shared_parameter_head_solved"])
        self.assertEqual(r["actual_checkpoint_tensor_binding"], "UNAVAILABLE")
        self.assertFalse(r["checkpoint_edit_authorized"])
        self.assertFalse(r["stochastic_fbsde_global_qualified"])
        self.assertFalse(r["external_efficacy_claimed"])
        self.assertEqual(r["model_forward_count"], 0)
        self.assertEqual(r["training_steps"], 0)
        self.assertEqual(r["checkpoint_mutation_count"], 0)

    def test_noncanonical_or_float_input_and_unknown_fields_reject(self):
        base = fixture(3, [[0], [1], [2]], [[0], [1], [2]])
        changes = [
            ("probabilities", [1 / 3, 1 / 3, 1 / 3]),
            ("probabilities", ["2/6", "1/3", "1/3"]),
            ("next_utilities", [[0], [1 << 80], [2]]),
            ("next_observation_cells", [False, 1, 2]),
        ]
        for key, value in changes:
            altered = copy.deepcopy(base)
            altered[key] = value
            with self.subTest(key=key), self.assertRaises(Denied):
                analyze(altered)
        altered = dict(base, external_efficacy_claimed=True)
        with self.assertRaises(Denied):
            analyze(altered)

    def test_duplicate_json_keys_and_oversize_input_reject(self):
        with self.assertRaises(Denied):
            run_bytes(b'{"schema":"a","schema":"b"}')
        with self.assertRaises(Denied):
            run_bytes(b" " * 65537)
        raw = json.dumps(fixture(3, [[0], [1], [2]], [[0], [1], [2]])).encode()
        r = run_bytes(raw)
        self.assertEqual(r["input_bytes"], len(raw))
        self.assertEqual(len(r["input_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
