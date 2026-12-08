"""Temporal population, unused-gradient and full-state qualification contracts."""

import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

import torch

from .model import tensor_digest
from .proper_fitting_worker_v4 import (
    completed_history,
    configure,
    initial_history,
    optimizer_for,
    validate_model,
)
from .sampled_model_v3 import SampledJointGeneratorV3
from .temporal_fitting_plan_v2 import (
    QUALIFICATION_REPLICATE,
    REPLICATES,
    SUBSETS,
    evaluation_case,
    population_check,
    role_namespace,
    source_order,
    training_cases,
    validate_chunk,
)
from .temporal_fitting_worker_v2 import (
    restore_checkpoint,
    roundtrip,
    save_checkpoint,
    train_update,
)


def fixture():
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(20261208077)
        model = SampledJointGeneratorV3(
            width=4, depth=1, mode="dual", observation="full_public", controller_width=4
        )
    configure(model)
    return model, optimizer_for(model), initial_history()


class TemporalFittingTests(unittest.TestCase):
    def setUp(self):
        retained = os.environ.get("HEPTA_TEMPORAL_TEST_ARTIFACTS")
        self.temporary = None if retained else tempfile.TemporaryDirectory()
        self.root = (
            Path(retained) / self._testMethodName
            if retained
            else Path(self.temporary.name)
        )
        if retained:
            self.root.mkdir(parents=True, exist_ok=False)

    def tearDown(self):
        if self.temporary:
            self.temporary.cleanup()

    def test_complete_population_and_h1_prefix_pairing(self):
        counts = population_check()
        self.assertEqual(
            (counts["optimizer_updates"], counts["training_core_transitions"]),
            (960, 80640),
        )
        self.assertEqual(
            (counts["TEST_conditional_tasks"], counts["TEST_actual_media_files"]),
            (13440, 215040),
        )
        for replicate in REPLICATES:
            self.assertEqual(set(source_order(replicate)), set(range(24)))
            for update in range(24):
                left = training_cases(update, "H1-U24", replicate)
                self.assertEqual(left, training_cases(update, "H1-U72", replicate))
                self.assertEqual({row["subset"] for row in left}, set(SUBSETS))

    def test_repeat_sources_new_noise_and_fresh_roles(self):
        for replicate in REPLICATES:
            first = training_cases(0, "H1-U72", replicate)
            second = training_cases(24, "H1-U72", replicate)
            self.assertEqual(first[0]["source_id"], second[0]["source_id"])
            first_seeds = {
                seed
                for row in first
                for key in ("seeds", "emission_seeds")
                for seed in row[key]
            }
            second_seeds = {
                seed
                for row in second
                for key in ("seeds", "emission_seeds")
                for seed in row[key]
            }
            self.assertFalse(first_seeds & second_seeds)
        self.assertNotEqual(role_namespace("TRAIN"), role_namespace("TEST"))
        self.assertNotEqual(
            role_namespace("QUALIFICATION_TEST"), role_namespace("TEST")
        )
        one, three = evaluation_case(2, 3, 1), evaluation_case(2, 3, 3)
        self.assertEqual(one["core_seeds"], three["core_seeds"])
        self.assertEqual(one["emission_seeds"], three["emission_seeds"])

    def test_invalid_chunks_and_role_substitution_rejected(self):
        for start, stop in ((0, 0), (0, 25), (-1, 3), (24, 25), (True, 2)):
            with self.assertRaises(ValueError):
                validate_chunk("H1-U24", start, stop)
        self.assertEqual(validate_chunk("H1-U72", 24, 48), tuple(range(24, 48)))
        with self.assertRaises(ValueError):
            training_cases(0, "H1-U24", REPLICATES[0], qualification=True)
        with self.assertRaises(ValueError):
            evaluation_case(0, 0, 1)
        with self.assertRaises(ValueError):
            evaluation_case(0, 1, 2)

    def test_Adam_None_skip_is_distinct_from_zero_gradient(self):
        absent = torch.nn.Parameter(torch.tensor([1.0], dtype=torch.float64))
        zero = torch.nn.Parameter(torch.tensor([1.0], dtype=torch.float64))
        optimizer = torch.optim.Adam([absent, zero], lr=0.001)
        absent.grad = torch.ones_like(absent)
        zero.grad = torch.ones_like(zero)
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
        before = absent.detach().clone()
        prior_state = copy.deepcopy(optimizer.state[absent])
        zero.grad = torch.zeros_like(zero)
        torch.nn.utils.clip_grad_norm_([absent, zero], 5.0)
        self.assertIsNone(absent.grad)
        optimizer.step()
        self.assertTrue(torch.equal(absent, before))
        self.assertFalse(torch.equal(zero, before))
        self.assertEqual(
            tensor_digest(optimizer.state[absent]), tensor_digest(prior_state)
        )

    def test_complete_cold_restore_preserves_mixed_None_and_Adam_state(self):
        model, optimizer, history = fixture()
        named = [
            (name, parameter)
            for name, parameter in model.named_parameters()
            if parameter.requires_grad
        ]

        def manual_fixture_step(target, opt):
            opt.zero_grad(set_to_none=True)
            for index, (_, parameter) in enumerate(
                (item for item in target.named_parameters() if item[1].requires_grad)
            ):
                if index % 3:
                    parameter.grad = torch.full_like(parameter, (index + 1) * 1e-4)
            torch.nn.utils.clip_grad_norm_(
                [p for p in target.parameters() if p.requires_grad], 5.0
            )
            opt.step()

        manual_fixture_step(model, optimizer)
        records = [
            {"case": {"subset": mask}, "objective": 0.01 * mask} for mask in SUBSETS
        ]
        history = completed_history(history, 0, records)
        binding = {
            "unit_fixture": "manual_tensor_gradient; no_public_task_or_scientific_endpoint"
        }
        path = self.root / "checkpoint.pt"
        receipt = save_checkpoint(model, optimizer, history, 1, path, bindings=binding)
        restored, restored_optimizer, restored_history, proof = roundtrip(
            model, optimizer, history, path, receipt, bindings=binding
        )
        self.assertTrue(proof["all_equal"])
        self.assertEqual(restored_history, history)
        self.assertTrue(any(parameter not in optimizer.state for _, parameter in named))
        manual_fixture_step(model, optimizer)
        manual_fixture_step(restored, restored_optimizer)
        self.assertEqual(validate_model(model), validate_model(restored))
        self.assertEqual(
            tensor_digest(optimizer.state_dict()),
            tensor_digest(restored_optimizer.state_dict()),
        )
        with self.assertRaises(ValueError):
            restore_checkpoint(
                path, receipt, bindings={"unit_fixture": "wrong_source_or_runtime"}
            )

    def test_complete_H1_qualified_update_retains_absent_core_gradients(self):
        model, optimizer, history = fixture()
        binding = {"unit_fixture": "new_complete_temporal_update"}
        result = train_update(
            model,
            optimizer,
            history,
            "H1-U24",
            QUALIFICATION_REPLICATE,
            0,
            self.root / "update",
            bindings=binding,
            qualification=True,
        )
        self.assertEqual(result["completed_masks"], 15)
        self.assertEqual(result["actual_latent_particle_paths"], 60)
        self.assertEqual(result["actual_core_transitions"], 60)
        self.assertFalse(result["None_gradients_written_as_zero"])
        self.assertTrue(result["actor_and_critics_unchanged"])
        raw = torch.load(
            self.root / "update/RAW_CORE_GRADIENTS.pt",
            map_location="cpu",
            weights_only=True,
        )["gradients"]
        self.assertTrue(any(value is None for value in raw.values()))
        for name, row in result["gradient_summary"]["parameters"].items():
            if (
                name.endswith(
                    (
                        "raw_recovery",
                        "raw_regeneration",
                        "raw_adaptation",
                        "raw_adaptation_decay",
                    )
                )
                or ".channel_gates." in name
            ):
                self.assertTrue(row["exact_zero"])
        cases = [
            json.loads(p.read_bytes())
            for p in (self.root / "update").glob("CASE-*.json")
        ]
        self.assertEqual({row["case"]["subset"] for row in cases}, set(SUBSETS))
        self.assertTrue(all(row["full_backward_completed"] for row in cases))
        # This is component qualification work in its own namespace. Compare
        # an actual complete second K4 update after restoring nonempty Adam;
        # never consume a formal TRAIN or fresh TEST conditional task here.
        path = self.root / "checkpoint-after-update-1.pt"
        receipt = save_checkpoint(model, optimizer, history, 1, path, bindings=binding)
        restored, restored_optimizer, restored_history = restore_checkpoint(
            path, receipt, bindings=binding
        )
        direct = train_update(
            model,
            optimizer,
            history,
            "H1-U24",
            QUALIFICATION_REPLICATE,
            1,
            self.root / "next-direct",
            bindings=binding,
            qualification=True,
        )
        resumed = train_update(
            restored,
            restored_optimizer,
            restored_history,
            "H1-U24",
            QUALIFICATION_REPLICATE,
            1,
            self.root / "next-restored",
            bindings=binding,
            qualification=True,
        )
        self.assertEqual(validate_model(model), validate_model(restored))
        self.assertEqual(
            tensor_digest(optimizer.state_dict()),
            tensor_digest(restored_optimizer.state_dict()),
        )
        self.assertEqual(history, restored_history)
        for key in (
            "mean_objective",
            "gradient_before_clip_sha256",
            "gradient_after_clip_sha256",
            "gradient_preclip_l2",
            "model_after_sha256",
            "optimizer_after_sha256",
        ):
            self.assertEqual(direct[key], resumed[key])
        with (self.root / "ACTUAL_CONTINUATION.json").open("x") as stream:
            json.dump(
                {
                    "scope": "component fixture; not a formal endpoint",
                    "actual_complete_updates": 3,
                    "actual_conditional_tasks": 45,
                    "actual_latent_particle_paths": 180,
                    "actual_core_transitions": 180,
                    "actual_media_files": 0,
                    "nonempty_Adam_cold_continuation_scientific_state_and_gradient_bitwise_equal": True,
                },
                stream,
                indent=2,
            )
            stream.write("\n")


if __name__ == "__main__":
    unittest.main()
