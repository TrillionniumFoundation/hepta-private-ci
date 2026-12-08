"""Offline sampled scores, logical clocks and independently keyed future draws."""

from dataclasses import FrozenInstanceError
import json
import os
from pathlib import Path
import tempfile
import unittest

import torch

from .budget_v3 import ACTIONS
from .mechanism_data import batch
from .model import tensor_digest
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_execution_contract_v3 import RestorationObserver
from .sampled_model_v3 import SampledJointGeneratorV3
from .sampled_random_streams_v3 import SampledSeedPlan, core_stream_name, stream_seeds
from .sampled_replay_v3 import UnsupportedSampledReplay, replay_sampled
from .sampled_runtime_v3 import execute_sampled


class SampledReplayTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1); torch.manual_seed(79)
        self.model = SampledJointGeneratorV3(4)
        public, self.target = batch([3], "sampled-replay-unit")
        self.public = {key: value.double() if value.is_floating_point() else value for key, value in public.items()}
        self.observer = RestorationObserver(self.target, namespace="sampled-replay-unit", source_id=3)
        retained = os.environ.get("HEPTA_QUALIFICATION_OUTPUT_ROOT")
        self.temporary = None if retained else tempfile.TemporaryDirectory()
        self.directory = Path(retained) / "replay" / self._testMethodName if retained else Path(self.temporary.name)
        if retained:
            self.directory.mkdir(parents=True, exist_ok=False)

    def tearDown(self):
        if self.temporary:
            self.temporary.cleanup()

    def execute(self, name, **kwargs):
        options = dict(initial_credits=115, horizon=2, strategy="fixed", fixed_actions=("image", "audio", "stop"),
                       resource_observation="logical_zero")
        options.update(kwargs)
        with torch.no_grad():
            return execute_sampled(self.model, self.public, self.observer, self.directory / name,
                                   seed=19, source_id=3, **options)

    def replay(self, name):
        return replay_sampled(self.model, self.public, self.observer, self.directory / name)

    def test_logical_clock_features_do_not_remove_any_measured_cost(self):
        episode = self.execute("logical")
        self.assertIsNone(episode.record["failure"])
        for action in episode.record["actions"]:
            self.assertEqual(action["control"]["elapsed_cpu_seconds"], 0.)
            self.assertEqual(action["control"]["elapsed_wall_seconds"], 0.)
        self.assertGreater(sum(row["physical_cost"] for row in episode.record["events"]), 0.)
        self.assertLess(episode.net_return, episode.record["service_only_return"])
        replay = self.replay("logical")
        self.assertEqual(replay.record["net_return"], episode.net_return)
        self.assertEqual(tensor_digest(replay.terminal_state.tensors()), episode.record["terminal_state_sha256"])
        self.assertTrue(torch.isfinite(replay.joint_log_probability))
        self.assertEqual(len([row for row in replay.conditional_scores if row["kind"] == "kernel"]), 2)

    def test_dynamic_replay_reconstructs_live_actor_core_and_emission_gradients(self):
        with torch.no_grad():
            self.model.actor[-1].bias.fill_(-30.)
            self.model.actor[-1].bias[ACTIONS.index("image")] = 30.
        episode = self.execute("dynamic", strategy="dynamic")
        self.assertEqual([row["selected_action"] for row in episode.record["actions"]], ["image", "image", "stop"])
        before = torch.random.get_rng_state().clone()
        replay = self.replay("dynamic")
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
        replay.joint_log_probability.backward()
        for prefix in ("actor.", "core.", "emissions."):
            gradients = [p.grad for name, p in self.model.named_parameters() if name.startswith(prefix) and p.grad is not None]
            self.assertTrue(gradients, prefix)
            self.assertTrue(all(bool(torch.isfinite(value).all()) for value in gradients), prefix)
            self.assertGreater(sum(float(value.abs().sum()) for value in gradients), 0., prefix)
        self.assertTrue(all(p.grad is None for name, p in self.model.named_parameters()
                            if name.startswith(("critic.", "delivery_critic."))))

    def test_measured_clocks_failures_and_degenerate_emission_cannot_be_relabelled_as_training(self):
        self.execute("measured", resource_observation="measured")
        self.execute("failure", declared_fault="after_core_trace")
        self.execute("argmax", deterministic_emission=True)
        for name, message in (("measured", "hardware clocks"), ("failure", "Failed episodes"), ("argmax", "Degenerate")):
            with self.assertRaisesRegex(UnsupportedSampledReplay, message):
                self.replay(name)

    def test_stochastic_initial_stop_retains_its_action_score_and_no_core_score(self):
        with torch.no_grad():
            self.model.actor[-1].bias.fill_(-30.)
            self.model.actor[-1].bias[ACTIONS.index("stop")] = 30.
        episode = self.execute("chosen-stop", strategy="dynamic", horizon=6)
        action, = episode.record["actions"]
        self.assertEqual(action["selected_action"], "stop")
        self.assertTrue(action["stochastic_draw"])
        self.assertTrue(action["policy_head_executed"])
        self.assertGreater(sum(action["legal_mask"]), 1)
        replay = self.replay("chosen-stop")
        self.assertEqual([(row["kind"], row["action_index"]) for row in replay.conditional_scores], [("action", 0)])
        self.assertEqual(float(replay.kernel_log_probability), 0.)
        self.assertEqual(episode.record["initial_rng_sha256"]["sampled_core"], episode.record["final_rng_sha256"]["sampled_core"])

    def test_trace_tampering_is_detected_before_gradient_reconstruction(self):
        episode = self.execute("tampered")
        path = self.directory / "tampered" / episode.core_trace_files[0]["path"]
        original = path.read_bytes()
        path.with_suffix(".ORIGINAL.bin").write_bytes(original)
        changed = bytearray(original); changed[len(changed) // 2] ^= 1
        path.write_bytes(changed)
        (self.directory / "tampered" / "TEST_INTENT.json").write_text(json.dumps({
            "intentional_corruption": path.name, "original_bytes_retained": path.with_suffix(".ORIGINAL.bin").name}) + "\n")
        with self.assertRaisesRegex(UnsupportedSampledReplay, "trace file changed"):
            self.replay("tampered")

    def test_prefix_is_independent_of_future_draw_and_suffix_but_future_noise_is_shared_across_suffixes(self):
        records, future_innovations = {}, {}
        for future in (51, 71):
            plan = SampledSeedPlan(19, 37, future, future + 1)
            for suffix in ("image", "audio"):
                name = f"branch-{future}-{suffix}"
                episode = self.execute(name, initial_credits=140, fixed_actions=("shared", suffix, "stop"), sampled_seed_plan=plan)
                self.assertIsNone(episode.record["failure"])
                self.assertEqual([row["core_stream"] for row in episode.record["actions"]],
                    ["sampled_core_prefix", "sampled_core_continuation", "sampled_core_continuation"])
                self.assertEqual(episode.record["sampled_seed_plan"], plan.receipt())
                records[future, suffix] = episode.record
                payload = torch.load(self.directory / name / episode.core_trace_files[1]["path"], weights_only=True)
                future_innovations[future, suffix] = tensor_digest([
                    {key: layer[key] for key in ("gaussian", "uniform")} for layer in payload["trace"]])
                replayed = self.replay(name)
                self.assertEqual(tensor_digest(replayed.terminal_state.tensors()), episode.record["terminal_state_sha256"])
        self.assertEqual(len({row["actions"][0]["after_state_sha256"] for row in records.values()}), 1)
        for future in (51, 71):
            self.assertEqual(future_innovations[future, "image"], future_innovations[future, "audio"])
        self.assertNotEqual(future_innovations[51, "image"], future_innovations[71, "image"])
        self.assertNotEqual(records[51, "image"]["terminal_state_sha256"], records[71, "image"]["terminal_state_sha256"])

    def test_frozen_baseline_is_bound_before_requests_and_never_exposed_in_features(self):
        history = HistoricalResidualBaseline()
        snapshot = history.begin_update(0, 2)
        episodes = [self.execute(f"batch-{index}", learning_baseline=snapshot) for index in range(2)]
        for index, episode in enumerate(episodes):
            self.assertEqual(episode.record["learning_baseline_receipt"], snapshot.receipt())
            self.assertEqual(episode.record["learning_baseline_receipt"]["prior_episodes"], 0)
            self.assertIsNone(episode.record["failure"])
            self.assertEqual(self.replay(f"batch-{index}").record["learning_baseline_receipt"], snapshot.receipt())
        history.commit(snapshot, [1., 2.])
        self.assertEqual(snapshot.mean, 0.)
        self.assertEqual(history.state()["mean"], 1.5)
        with self.assertRaisesRegex(ValueError, "logical clocks"):
            self.execute("bad-learning-clock", resource_observation="measured", learning_baseline=snapshot)

    def test_seed_plan_rejects_aliased_streams_mutation_and_implicit_conversion(self):
        plan = SampledSeedPlan(19, 37, 51, 52)
        self.assertEqual(core_stream_name(0, plan), "sampled_core_prefix")
        self.assertEqual(core_stream_name(1, plan), "sampled_core_continuation")
        self.assertEqual(len(stream_seeds(19, plan)), 4)
        with self.assertRaises(FrozenInstanceError):
            plan.prefix_core_seed = 99
        with self.assertRaises(ValueError):
            SampledSeedPlan(19, 19, 51, 52)
        with self.assertRaises(ValueError):
            SampledSeedPlan(19, 37, 51, 52, prefix_content_transitions=2)
        with self.assertRaises(ValueError):
            stream_seeds(18, plan)
        with self.assertRaises(ValueError):
            stream_seeds(19, plan.receipt())


if __name__ == "__main__":
    unittest.main()
