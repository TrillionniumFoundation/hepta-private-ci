"""Actual sampled ancestor transfer, public prefix extraction and failed outputs."""

from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

import torch

from .mechanism_data import batch
from .model import JointGenerator, tensor_digest
from .sampled_branch_dataset_v3 import BranchPlan
from .sampled_branch_worker_v3 import load_sampled_ancestor, reconstruct_public_prefix, _verify_actual_record
from .sampled_execution_contract_v3 import RestorationObserver
from .sampled_random_streams_v3 import SampledSeedPlan
from .sampled_runtime_v3 import execute_sampled


class SampledBranchWorkerTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1); torch.manual_seed(135)
        retained = os.environ.get("HEPTA_QUALIFICATION_OUTPUT_ROOT")
        self.temporary = None if retained else tempfile.TemporaryDirectory()
        self.directory = (Path(retained) / "branch-worker" / self._testMethodName
                          if retained else Path(self.temporary.name))
        self.directory.mkdir(parents=True, exist_ok=not retained)
        ancestor = JointGenerator(width=2)
        self.path = self.directory / "ANCESTOR.pt"
        torch.save({"model": ancestor.state_dict(), "config": ancestor.config}, self.path)
        self.entry = {"path": self.path.name, "file_sha256": hashlib.sha256(self.path.read_bytes()).hexdigest(),
                      "model_sha256": tensor_digest(ancestor.state_dict()), "width": 2, "mode": "dual"}

    def tearDown(self):
        if self.temporary is not None:
            self.temporary.cleanup()

    def test_explicit_new_profile_import_checks_all_tensor_values_without_rng_mutation(self):
        before = torch.random.get_rng_state().clone()
        model, receipt = load_sampled_ancestor(self.directory, self.entry)
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
        self.assertFalse(receipt["trained_under_sampled_law"])
        self.assertFalse(receipt["old_episode_restore_claimed"])
        self.assertTrue(receipt["all_generator_fields_imported"])
        self.assertTrue(all(p.dtype == torch.float64 for p in model.parameters()))
        payload = torch.load(self.path, weights_only=True)
        payload["model"][receipt["transferred_names"][0]].add_(.01)
        torch.save(payload, self.path)
        changed = {**self.entry, "file_sha256": hashlib.sha256(self.path.read_bytes()).hexdigest()}
        with self.assertRaisesRegex(ValueError, "tensor identity"):
            load_sampled_ancestor(self.directory, changed)

    def test_public_prefix_is_equal_across_futures_and_input_view_hides_prefix_innovations(self):
        model, _ = load_sampled_ancestor(self.directory, self.entry)
        cases = [c for c in BranchPlan(True).cases("QUALIFICATION")
                 if c.ancestor == "hepta-17-32" and c.source_id == 0 and c.suffix == ("image", "stop")]
        public, target = batch([0], cases[0].source_namespace)
        public = {k: v.double() if v.is_floating_point() else v for k, v in public.items()}
        observer = RestorationObserver(target, namespace=cases[0].source_namespace, source_id=0)
        features, rows = [], []
        for index, case in enumerate(cases):
            directory = self.directory / str(index)
            with torch.no_grad():
                episode = execute_sampled(model, public, observer, directory,
                    seed=case.seeds.policy_seed, source_id=0, initial_credits=140, horizon=2,
                    strategy="fixed", fixed_actions=case.actions, resource_observation="logical_zero",
                    sampled_seed_plan=SampledSeedPlan(**asdict(case.seeds)))
            self.assertIsNone(episode.record["failure"])
            self.assertEqual(len(episode.record["artifact_sha256"]), 4)
            _verify_actual_record(directory, episode.record)
            features.append(reconstruct_public_prefix(model, public, case, directory)); rows.append(episode.record)
        self.assertEqual(len({f["input_history_sha256"] for f in features}), 1)
        for prefix in (0, 1):
            chosen = [f for c, f in zip(cases, features) if c.prefix_draw == prefix]
            self.assertEqual(len({f["innovation_sha256"] for f in chosen}), 1)
        for row in rows:
            self.assertEqual(row["actions"][0]["core_stream"], "sampled_core_prefix")
            self.assertEqual(row["actions"][1]["core_stream"], "sampled_core_continuation")
            self.assertEqual(row["initial_rng_sha256"]["policy"], row["final_rng_sha256"]["policy"])

    def test_after_readback_failure_keeps_four_files_full_cost_and_public_prefix(self):
        model, _ = load_sampled_ancestor(self.directory, self.entry)
        case = next(c for c in BranchPlan(True).cases("QUALIFICATION") if c.suffix == ("stop",))
        public, target = batch([case.source_id], case.source_namespace)
        public = {k: v.double() if v.is_floating_point() else v for k, v in public.items()}
        observer = RestorationObserver(target, namespace=case.source_namespace, source_id=case.source_id)
        directory = self.directory / "fault"
        with torch.no_grad():
            episode = execute_sampled(model, public, observer, directory,
                seed=case.seeds.policy_seed, source_id=case.source_id, initial_credits=140, horizon=2,
                strategy="fixed", fixed_actions=case.actions, resource_observation="logical_zero",
                sampled_seed_plan=SampledSeedPlan(**asdict(case.seeds)), declared_fault="after_readback")
        self.assertIsNotNone(episode.record["failure"])
        self.assertEqual(len(episode.record["artifact_sha256"]), 4)
        self.assertEqual(episode.record["observed_utility"], -1.)
        self.assertLess(episode.record["net_with_audit_close"], -1.)
        _verify_actual_record(directory, episode.record)
        self.assertIsNotNone(reconstruct_public_prefix(model, public, case, directory))
        changed = json.loads((directory / "TRAJECTORY.json").read_text())
        changed["events"][0]["service_cost"] += .01
        with self.assertRaisesRegex(ValueError, "cost ledger"):
            _verify_actual_record(directory, changed)


if __name__ == "__main__":
    unittest.main()
