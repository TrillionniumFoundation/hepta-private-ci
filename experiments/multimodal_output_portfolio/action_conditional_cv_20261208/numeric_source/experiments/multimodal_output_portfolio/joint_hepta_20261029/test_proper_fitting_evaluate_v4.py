"""Independent retained-array checks and exact readback/replay of diagnostics."""

import math
import os
from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from .model import CLASSES, tensor_digest
from .proper_fitting_evaluate_v4 import evaluate_case
from .proper_fitting_worker_v4 import configure
from .sampled_model_v3 import SampledJointGeneratorV3


def fixture():
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(2026120747)
        model = SampledJointGeneratorV3(width=4, depth=1, mode="dual", observation="full_public", controller_width=4)
    return configure(model)


class ProperFittingEvaluationTests(unittest.TestCase):
    def setUp(self):
        retained = os.environ.get("HEPTA_PROPER_EVAL_TEST_ARTIFACTS")
        self.temporary = None if retained else tempfile.TemporaryDirectory()
        self.root = Path(retained) / self._testMethodName if retained else Path(self.temporary.name)
        if retained:
            self.root.mkdir(parents=True, exist_ok=False)

    def tearDown(self):
        if self.temporary:
            self.temporary.cleanup()

    def test_real_files_repeat_and_retained_arrays_reproduce_all_scalar_scores(self):
        model = fixture(); before = tensor_digest(model.state_dict()); ambient = torch.random.get_rng_state().clone()
        first = evaluate_case(model, 0, 2, self.root / "first", qualification=True)
        second = evaluate_case(model, 0, 2, self.root / "replay", qualification=True)
        self.assertEqual(first["particles"], second["particles"])
        self.assertTrue(all(row["complete_H_log_mass"] is None and row["complete_H_log_mass_status"] ==
            "not_computed_in_the_forward_only_no_grad_profile" for row in first["particles"]))
        self.assertEqual(first["deliveries"], second["deliveries"])
        self.assertEqual(first["normalized_joint_log_mean_emission"], second["normalized_joint_log_mean_emission"])
        self.assertEqual(tensor_digest(model.state_dict()), before)
        self.assertTrue(torch.equal(ambient, torch.random.get_rng_state()))
        self.assertEqual(first["actual_generation_media_files"], 16)
        with np.load(self.root / "first/PARTICLES.npz", allow_pickle=False) as arrays:
            a, b = arrays["kernel_targets"].tolist(), arrays["kernel_pairs"].tolist()
            actual = 2 * math.fsum(a) / 4 - math.fsum(b[i][j] for i in range(4) for j in range(4) if i != j) / 12
            self.assertAlmostEqual(actual, first["joint_kernel_U_statistic_K4"], delta=2e-15)
            for head, (name, classes) in enumerate(zip(("shape", "tone"), CLASSES, strict=True)):
                p = arrays[f"text_head_{head}"].tolist(); n = len(p)
                pair = math.fsum(math.fsum(x * y for x, y in zip(p[i], p[j], strict=True))
                                 for i in range(n) for j in range(n) if i != j) / (n * (n - 1))
                target = first["text"][name]["unbiased_Brier"]
                label = int(np.load(self.root / "first/TARGET.npz", allow_pickle=False)["text"][head])
                brier = pair - 2 * math.fsum(row[label] for row in p) / n + 1.
                self.assertAlmostEqual(brier, target["unbiased_pair_squared_error"], delta=2e-15)
                self.assertEqual(len(target["mean_probability"]), classes)
        self.assertEqual(first["text"]["shape"]["known_conditional_law"], (.55, .25, .15, .05))
        self.assertIsNone(first["text"]["tone"]["known_conditional_law"])

    def test_instruction_calibration_retains_complete_heads_and_actual_media(self):
        result = evaluate_case(fixture(), 1, 8, self.root / "instruction", qualification=True)
        self.assertEqual(result["actual_bundles"], 4)
        for name, classes in zip(("shape", "tone"), CLASSES, strict=True):
            item = result["text"][name]
            self.assertEqual(sum(item["known_conditional_law"]), 1.)
            self.assertEqual(max(item["known_conditional_law"]), 1.)
            self.assertEqual(item["known_law_calibration"], item["unbiased_Brier"])
            self.assertEqual(len(item["unbiased_Brier"]["mean_probability"]), classes)
        for delivery in result["deliveries"]:
            self.assertEqual(set(delivery["files"]), {"image", "audio", "video", "text"})
            self.assertTrue(all(row["public_known_coordinates"] == 0
                                for row in delivery["known_coordinate_diagnostics"].values()))

    def test_out_of_role_source_is_rejected_before_any_file_or_draw(self):
        model = fixture(); before = torch.random.get_rng_state().clone()
        with self.assertRaises(ValueError):
            evaluate_case(model, 2, 8, self.root / "bad", qualification=True)
        self.assertFalse((self.root / "bad").exists())
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))


if __name__ == "__main__":
    unittest.main()
