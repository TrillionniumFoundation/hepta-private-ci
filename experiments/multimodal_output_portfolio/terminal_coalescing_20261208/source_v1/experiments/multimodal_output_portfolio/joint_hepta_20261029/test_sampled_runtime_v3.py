"""Actual four-file sampled execution, failure population and exact state replay."""

import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import unittest

import torch

from .budget_v3 import ACTIONS, FEES, InfeasibleBudget, ServiceBudget
from .mechanism_data import batch
from .media import read_bundle
from .model import tensor_digest
from .model_v3 import JointGeneratorV3
from .sampled_execution_contract_v3 import RestorationObserver
from .sampled_model_v3 import SampledJointGeneratorV3, SampledStateV3
from .sampled_runtime_v3 import execute_sampled


class SampledRuntimeTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1); torch.manual_seed(819)
        self.model = SampledJointGeneratorV3(width=4)
        public, self.target = batch([2], "sampled-runtime-unit")
        self.public = {key: value.double() if value.is_floating_point() else value for key, value in public.items()}
        self.observer = RestorationObserver(self.target, namespace="sampled-runtime-unit", source_id=2)
        retained = os.environ.get("HEPTA_QUALIFICATION_OUTPUT_ROOT")
        if retained:
            self.directory = Path(retained) / self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
            self.temporary = None
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)

    def tearDown(self):
        if self.temporary is not None:
            self.temporary.cleanup()

    def execute(self, name, **kwargs):
        with torch.no_grad():
            return execute_sampled(self.model, self.public, self.observer, self.directory / name,
                                   seed=19, source_id=2, **kwargs)

    def assert_cost_chain(self, episode):
        record = episode.record
        budget = ServiceBudget(record["budget"]["initial_service_credits"])
        for event in record["events"]:
            self.assertEqual(event["before"], budget.receipt())
            self.assertGreaterEqual(event["physical_cost"], 0.)
            self.assertEqual(event["service_credits"], FEES[event["action"]])
            self.assertAlmostEqual(event["amount"], event["physical_cost"] + event["service_cost"])
            budget = budget.charge(event["action"])
            self.assertEqual(event["after"], budget.receipt())
        self.assertEqual(budget.receipt(), record["budget"])
        self.assertEqual(budget.phase, "delivered")
        self.assertAlmostEqual(record["actual_cost"], math.fsum(event["amount"] for event in record["events"]))
        self.assertAlmostEqual(episode.net_return, record["observed_utility"] - record["actual_cost"])
        for name in ("parameter", "auxiliary", "source", "model_execution", "observer"):
            self.assertTrue(record[name + "_snapshot_unchanged"])

    def test_minimum_budget_delivers_and_reopens_four_files_without_core_or_policy_draws(self):
        before = torch.random.get_rng_state().clone()
        episode = self.execute("minimum", initial_credits=65, strategy="dynamic", deterministic_emission=True)
        self.assertIsNone(episode.record["failure"])
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
        self.assertEqual([e["action"] for e in episode.record["events"]], ["encode", "stop", "delivery"])
        self.assertTrue(episode.terminal_state.stopped)
        self.assertEqual(episode.terminal_state.core_transition_count, 0)
        self.assertEqual(episode.record["budget"]["remaining_service_credits"], 0)
        self.assertEqual(episode.core_trace_files, [])
        for name in ("policy", "sampled_core", "emission"):
            self.assertEqual(episode.record["initial_rng_sha256"][name], episode.record["final_rng_sha256"][name])
        self.assertFalse(episode.record["actions"][0]["policy_head_executed"])
        reopened, hashes = read_bundle(self.directory / "minimum" / "outputs")
        self.assertEqual(hashes, episode.record["artifact_sha256"]); self.assertEqual(len(hashes), 4)
        self.assertEqual(self.observer(reopened), episode.record["observed_utility"])
        close = json.loads((self.directory / "minimum" / "AUDIT_CLOSE.json").read_text())
        self.assertEqual(close["trajectory_sha256"], hashlib.sha256((self.directory / "minimum" / "TRAJECTORY.json").read_bytes()).hexdigest())
        self.assertEqual(close["net_with_audit_close"], episode.record["net_with_audit_close"])
        self.assertLessEqual(close["net_with_audit_close"], episode.net_return)
        self.assert_cost_chain(episode)

    def test_actual_trace_replays_every_state_and_file_without_replaying_measured_clocks(self):
        episode = self.execute("original", initial_credits=115, strategy="fixed", fixed_actions=("image", "audio", "stop"))
        repeated = self.execute("same_streams", initial_credits=115, strategy="fixed", fixed_actions=("image", "audio", "stop"))
        self.assertIsNone(episode.record["failure"]); self.assertIsNone(repeated.record["failure"])
        self.assertEqual(len(episode.core_trace_files), 2)
        self.assertEqual(episode.record["artifact_sha256"], repeated.record["artifact_sha256"])
        self.assertEqual(episode.record["terminal_state_sha256"], repeated.record["terminal_state_sha256"])
        traces = {row["action_index"]: row for row in episode.core_trace_files}
        before = torch.random.get_rng_state().clone()
        with torch.no_grad():
            state = self.model.encode(self.public)
            for index, action in enumerate(episode.record["actions"]):
                self.assertEqual(tensor_digest(state.tensors()), action["before_state_sha256"])
                noise = None
                if index in traces:
                    path = self.directory / "original" / traces[index]["path"]
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), traces[index]["sha256"])
                    payload = torch.load(path, weights_only=True, map_location="cpu")
                    self.assertEqual(tensor_digest(payload), traces[index]["tensor_tree_sha256"])
                    self.assertIsNone(payload["kernel_log_mass"])
                    noise = [{name: row[name] for name in ("gaussian", "uniform")} for row in payload["trace"]]
                state, auxiliary = self.model.advance(state, action["selected_action"], self.public, innovations=noise)
                self.assertEqual(tensor_digest(state.tensors()), action["after_state_sha256"])
                self.assertEqual(auxiliary["sampled_receipt"], action["transition"])
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
        self.assertEqual(tensor_digest(state.tensors()), episode.record["terminal_state_sha256"])
        self.assert_cost_chain(episode); self.assert_cost_chain(repeated)

    def test_dynamic_policy_draw_is_masked_and_forced_stop_consumes_no_extra_draw(self):
        with torch.no_grad():
            self.model.actor[-1].bias[ACTIONS.index("image")] = 30.
            self.model.actor[-1].bias[ACTIONS.index("stop")] = -30.
        episode = self.execute("dynamic", initial_credits=90)
        actions = episode.record["actions"]
        self.assertEqual([r["selected_action"] for r in actions], ["image", "stop"])
        self.assertEqual([r["policy_head_executed"] for r in actions], [True, False])
        self.assertEqual([r["stochastic_draw"] for r in actions], [True, False])
        self.assertEqual(actions[0]["joint_action_probabilities"][ACTIONS.index("shared")], 0.)
        for action in actions:
            self.assertTrue(all(allowed or probability == 0. for allowed, probability in
                                zip(action["legal_mask"], action["joint_action_probabilities"], strict=True)))
        rng = torch.Generator().manual_seed(19)
        torch.multinomial(torch.tensor([actions[0]["joint_action_probabilities"]], dtype=torch.float64), 1, generator=rng)
        self.assertEqual(tensor_digest(rng.get_state()), episode.record["final_rng_sha256"]["policy"])
        self.assert_cost_chain(episode)

    def test_cached_verify_is_not_dispatched_twice_or_given_core_noise(self):
        episode = self.execute("verify", initial_credits=190, strategy="fixed", fixed_actions=("verify", "verify", "shared"))
        self.assertEqual([r["selected_action"] for r in episode.record["actions"]], ["verify", "stop"])
        self.assertEqual(episode.record["budget"]["spent_service_credits"], 95)
        self.assertTrue(episode.terminal_state.verify_fresh)
        self.assertEqual(episode.core_trace_files, [])
        self.assertEqual(episode.record["initial_rng_sha256"]["sampled_core"], episode.record["final_rng_sha256"]["sampled_core"])
        self.assert_cost_chain(episode)

    def test_declared_failures_retain_population_charge_and_completed_trace(self):
        for fault in ("before_core", "after_core_trace", "after_readback"):
            episode = self.execute(fault, initial_credits=115, strategy="fixed", fixed_actions=("shared", "stop"), declared_fault=fault)
            self.assertIn("declared_qualification_fault", episode.record["failure"])
            self.assertTrue(episode.record["declared_fault_triggered"])
            self.assertEqual(episode.record["observed_utility"], -1.)
            self.assertEqual(episode.record["budget"]["spent_service_credits"], 105)
            self.assertEqual(len(episode.core_trace_files), 0 if fault == "before_core" else 1)
            self.assertEqual(len(episode.record["artifact_sha256"]), 4 if fault == "after_readback" else 0)
            if fault == "before_core":
                self.assertEqual(episode.record["initial_rng_sha256"]["sampled_core"], episode.record["final_rng_sha256"]["sampled_core"])
            self.assert_cost_chain(episode)

    def test_admitted_invalid_public_input_is_failure_mass_and_settles_delivery(self):
        self.public["image"][0, 0, 0, 0] = float("nan")
        episode = self.execute("bad_input", initial_credits=65, strategy="stop0")
        self.assertIn("encode_failed", episode.record["failure"])
        self.assertIsNone(episode.terminal_state)
        self.assertEqual(episode.record["observed_utility"], -1.)
        self.assertEqual(episode.record["artifact_sha256"], {})
        self.assert_cost_chain(episode)

    def test_unregistered_execution_rejects_before_files_or_rng(self):
        path = self.directory / "rejected"
        before = torch.random.get_rng_state().clone()
        with self.assertRaisesRegex(ValueError, "no_grad"):
            execute_sampled(self.model, self.public, self.observer, path, seed=19, source_id=2)
        with torch.no_grad():
            with self.assertRaises(InfeasibleBudget):
                execute_sampled(self.model, self.public, self.observer, path, seed=19, source_id=2, initial_credits=64)
            with self.assertRaisesRegex(ValueError, "registered"):
                execute_sampled(self.model, self.public, lambda _: 1., path, seed=19, source_id=2)
            with self.assertRaisesRegex(ValueError, "source_id"):
                execute_sampled(self.model, self.public, self.observer, path, seed=19, source_id=3)
            self.model.core.mode = "ordinary"
            with self.assertRaisesRegex(ValueError, "attributes"):
                execute_sampled(self.model, self.public, self.observer, path, seed=19, source_id=2)
        self.assertFalse(path.exists())
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))

    def test_profile_identity_binds_observer_even_for_the_same_target_and_files(self):
        first = self.execute("namespace_one", initial_credits=65, strategy="stop0", deterministic_emission=True)
        self.observer = RestorationObserver(self.target, namespace="different-registered-namespace", source_id=2)
        second = self.execute("namespace_two", initial_credits=65, strategy="stop0", deterministic_emission=True)
        self.assertEqual(first.record["parameter_snapshot_sha256"], second.record["parameter_snapshot_sha256"])
        self.assertEqual(first.record["artifact_sha256"], second.record["artifact_sha256"])
        self.assertNotEqual(first.record["observer_snapshot_sha256"], second.record["observer_snapshot_sha256"])
        self.assertNotEqual(first.record["policy_snapshot_sha256"], second.record["policy_snapshot_sha256"])

    def test_sampled_constructor_preserves_weights_and_rng_but_rejects_mean_state(self):
        torch.manual_seed(91); mean = JointGeneratorV3(4, observation="ordered_core").double()
        after_mean = torch.random.get_rng_state().clone()
        torch.manual_seed(91); sampled = SampledJointGeneratorV3(4)
        self.assertTrue(torch.equal(after_mean, torch.random.get_rng_state()))
        self.assertEqual(tensor_digest(mean.state_dict()), tensor_digest(sampled.state_dict()))
        with torch.no_grad():
            mean_state, sampled_state = mean.encode(self.public), sampled.encode(self.public)
            with self.assertRaisesRegex(ValueError, "own state profile"):
                sampled.validate_state(mean_state)
            self.assertIs(type(sampled_state), SampledStateV3)
            self.assertTrue(torch.equal(mean_state.context, sampled_state.context))
            sampled_state.core_transition_count = 1
            with self.assertRaisesRegex(ValueError, "transition count"):
                sampled.validate_state(sampled_state)


if __name__ == "__main__":
    unittest.main()
