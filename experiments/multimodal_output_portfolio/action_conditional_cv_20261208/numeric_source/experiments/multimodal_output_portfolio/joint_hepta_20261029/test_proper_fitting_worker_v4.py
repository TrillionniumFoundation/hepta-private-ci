"""Actual updates, exact cold restore, frozen history and failed-batch retention."""

import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import torch

from . import proper_fitting_worker_v4 as worker
from .contract import digest
from .model import tensor_digest
from .proper_fitting_plan_v4 import ARMS, SUBSETS, training_cases
from .sampled_execution_contract_v3 import model_execution_snapshot
from .sampled_model_v3 import SampledJointGeneratorV3


def fixture():
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(2026120741)
        model = SampledJointGeneratorV3(width=4, depth=1, mode="dual", observation="full_public", controller_width=4)
    worker.configure(model)
    return model, worker.optimizer_for(model), worker.initial_history()


class ProperFittingWorkerTests(unittest.TestCase):
    def setUp(self):
        retained = os.environ.get("HEPTA_PROPER_FIT_TEST_ARTIFACTS")
        self.temporary = None if retained else tempfile.TemporaryDirectory()
        self.root = Path(retained) / self._testMethodName if retained else Path(self.temporary.name)
        if retained:
            self.root.mkdir(parents=True, exist_ok=False)

    def tearDown(self):
        if self.temporary:
            self.temporary.cleanup()

    def test_all_five_actual_arms_two_updates_and_cold_restore_match(self):
        ambient = torch.random.get_rng_state().clone()
        rows = []
        for arm in ARMS:
            root = self.root / arm; root.mkdir()
            model, optimizer, history = fixture()
            initial = tensor_digest(model.state_dict())
            first = worker.train_update(model, optimizer, history, arm, 0, root / "u0", qualification=True)
            self.assertNotEqual(tensor_digest(model.state_dict()), initial)
            self.assertEqual(history["completed_updates"], 1)
            self.assertEqual({r["count"] for r in history["rows"]}, {1})
            binding = {"fixture": "all-five-arm-cold-restore", "arm": arm}
            checkpoint = root / "CHECKPOINT-001.pt"
            receipt = worker.checkpoint(model, optimizer, history, arm, 1, checkpoint, bindings=binding)
            restored, restored_optimizer, restored_history = worker.restore(checkpoint, receipt, bindings=binding)
            self.assertEqual(model_execution_snapshot(model), model_execution_snapshot(restored))
            second = worker.train_update(model, optimizer, history, arm, 1, root / "u1", qualification=True)
            replay = worker.train_update(restored, restored_optimizer, restored_history, arm, 1, root / "u1-restored", qualification=True)
            self.assertEqual(model_execution_snapshot(model), model_execution_snapshot(restored))
            self.assertEqual(tensor_digest(optimizer.state_dict()), tensor_digest(restored_optimizer.state_dict()))
            self.assertEqual(history, restored_history)
            for key in ("mean_objective", "gradient_before_clip_sha256", "gradient_after_clip_sha256",
                        "model_after_sha256", "optimizer_after_sha256", "gradient_preclip_l2"):
                self.assertEqual(second[key], replay[key])
            for result in (first, second, replay):
                self.assertEqual(result["completed_masks"], 15)
                self.assertTrue(result["actor_and_critics_unchanged"])
            prior = {r["subset"]: r["mean"] for r in first["history_after"]["rows"]}
            for path in (root / "u1").glob("CASE-*.json"):
                case = json.loads(path.read_text())
                self.assertEqual(case["baseline_from_prior_completed_updates"], prior[case["case"]["subset"]])
            rows.append({"arm": arm, "first": first, "second": second, "restored": replay,
                         "checkpoint": receipt, "actual_state_optimizer_history_exact": True})
        self.assertTrue(torch.equal(ambient, torch.random.get_rng_state()))
        worker.write_json(self.root / "FIVE_ARM_RESTORE.json", {"arms": rows,
            "actual_updates_including_restored_replays": 15, "actual_latent_paths": 630,
            "canonical_kernel_bundles": 180, "natural_media_or_formal_training": False})

    def test_late_file_write_failure_keeps_history_and_optimizer_uncommitted(self):
        model, optimizer, history = fixture()
        initial = digest(model_execution_snapshot(model)); before_optimizer = tensor_digest(optimizer.state_dict())
        before_history = copy.deepcopy(history); original_write = worker.write_json

        def fail_seventh_receipt(path, value):
            if Path(path).name == "CASE-07.json":
                raise OSError("Declared qualification-only late receipt write fault")
            return original_write(path, value)

        with patch.object(worker, "write_json", fail_seventh_receipt):
            with self.assertRaisesRegex(OSError, "late receipt"):
                worker.train_update(model, optimizer, history, "reconstruction_k1", 0, self.root / "failed", qualification=True)
        self.assertEqual(digest(model_execution_snapshot(model)), initial)
        self.assertEqual(tensor_digest(optimizer.state_dict()), before_optimizer)
        self.assertEqual(history, before_history)
        self.assertEqual(len(list((self.root / "failed").glob("CASE-*.json"))), 7)
        self.assertFalse((self.root / "failed/UPDATE.json").exists())
        worker.write_json(self.root / "EXPECTED_FAILURE.json", {"fault": "test_only_receipt_write_after_eighth_objective",
            "retained_completed_receipts": 7, "history_unchanged": True, "optimizer_unchanged": True,
            "parameters_unchanged": True, "no_success_only_or_automatic_retry": True})

    def test_incomplete_history_and_unfrozen_heads_or_optimizer_fail_before_update(self):
        model, optimizer, history = fixture()
        incomplete = [{"case": {"subset": m}, "objective": 1.} for m in SUBSETS[:-1]]
        with self.assertRaises(ValueError):
            worker.completed_history(history, 0, incomplete)
        self.assertEqual(history, worker.initial_history())
        optimizer.param_groups[0]["lr"] = .002
        with self.assertRaises(ValueError):
            worker.train_update(model, optimizer, history, "joint_bound_k1", 0, self.root / "bad-optimizer", qualification=True)
        self.assertFalse((self.root / "bad-optimizer").exists())
        optimizer.param_groups[0]["lr"] = .001
        next(model.actor.parameters()).requires_grad_(True)
        with self.assertRaises(ValueError):
            worker.train_update(model, optimizer, history, "joint_bound_k1", 0, self.root / "bad-head", qualification=True)
        self.assertFalse((self.root / "bad-head").exists())

    def test_checkpoint_rejects_independently_wrong_binding_and_changed_execution(self):
        model, optimizer, history = fixture(); binding = {"fixture": "independent-binding"}
        path = self.root / "original.pt"
        receipt = worker.checkpoint(model, optimizer, history, ARMS[0], 0, path, bindings=binding)
        with self.assertRaises(ValueError):
            worker.restore(path, receipt, bindings={"fixture": "different"})
        payload = torch.load(path, map_location="cpu", weights_only=True)
        payload["execution"]["modules"]["emissions.image"]["training"] = True
        changed = self.root / "changed.pt"
        with changed.open("xb") as stream:
            torch.save(payload, stream)
        changed_receipt = {**receipt, "file_sha256": worker.sha(changed),
            "bytes": changed.stat().st_size,
            "payload_sha256": tensor_digest(payload), "model_execution_sha256": digest(payload["execution"])}
        with self.assertRaisesRegex(ValueError, "execution environment"):
            worker.restore(changed, changed_receipt, bindings=binding)

    def test_detached_history_baseline_does_not_change_finite_population_gradient(self):
        # Exact enumeration of a Bernoulli event with theta-dependent smooth
        # payoff. Different histories change variance, never the expectation.
        for baseline in (-17., .3, 22.):
            expected = []
            for event in (0, 1):
                theta = torch.tensor(.21, dtype=torch.float64, requires_grad=True)
                probability = theta.sigmoid()
                mass = probability if event else 1 - probability
                value = (theta + event).square()
                surrogate = value + (value.detach() - baseline) * mass.log()
                gradient, = torch.autograd.grad(surrogate, theta)
                expected.append(mass.detach() * gradient)
            theta = torch.tensor(.21, dtype=torch.float64, requires_grad=True)
            population = (1 - theta.sigmoid()) * theta.square() + theta.sigmoid() * (theta + 1).square()
            exact, = torch.autograd.grad(population, theta)
            self.assertAlmostEqual(float(torch.stack(expected).sum()), float(exact), delta=3e-15)


if __name__ == "__main__":
    unittest.main()
