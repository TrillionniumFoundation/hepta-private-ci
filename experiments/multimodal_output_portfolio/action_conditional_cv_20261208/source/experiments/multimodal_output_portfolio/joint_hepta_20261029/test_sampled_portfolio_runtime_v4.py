"""Real four-file online decisions, information masks and charged failures."""

import inspect
import math
import os
from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from .budget_v3 import FEES, UNIT, ServiceBudget
from .mechanism_data import batch
from .media import read_bundle
from .model import tensor_digest
from .model_v3 import ControlContext
from .online_portfolio_policy_v4 import ARMS, OnlinePortfolioPolicyV4
from .portfolio_ridge_v4 import PortfolioRidgeV4
from .sampled_branch_study_v3 import static_schedules
from .sampled_execution_contract_v3 import RestorationObserver
from .sampled_model_v3 import SampledJointGeneratorV3
from .sampled_portfolio_runtime_v4 import execute_portfolio
from .sampled_random_streams_v3 import SampledSeedPlan
from .sampled_runtime_v3 import execute_sampled


class OnlinePortfolioRuntimeTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        torch.manual_seed(9700700)
        self.model = SampledJointGeneratorV3(width=4, observation="full_public").eval()
        public, self.target = batch([2], "closure-v4-online-runtime-qualification")
        self.public = {key: value.double() if value.is_floating_point() else value for key, value in public.items()}
        self.observer = RestorationObserver(self.target, namespace="closure-v4-online-runtime-qualification", source_id=2)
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

    def policy(self, arm, choice=0, model=None):
        model = self.model if model is None else model
        outputs = 41 if arm == "initial_public_q41" else 5
        head = None
        if arm not in {"stop0", "global_fixed"}:
            width = model.feature_width
            intercept = np.ones(outputs, dtype=np.float64)
            intercept[choice] = .1
            head = PortfolioRidgeV4(np.zeros(width), np.ones(width),
                                    np.zeros((width, outputs)), intercept, 4, outputs)
        fixed = ("verify", "image", "stop") if arm == "global_fixed" else None
        return OnlinePortfolioPolicyV4(arm, tensor_digest(model.state_dict()), "b" * 64, head, fixed)

    def execute(self, name, policy, plan=None, **kwargs):
        plan = SampledSeedPlan(19, 29, 39, 49) if plan is None else plan
        with torch.no_grad():
            return execute_portfolio(self.model, self.public, self.observer, self.directory / name,
                selector=policy, seed=plan.policy_seed, source_id=2, sampled_seed_plan=plan, **kwargs)

    def assert_settlement(self, episode):
        record = episode.record
        budget = ServiceBudget(140)
        for event in record["events"]:
            self.assertEqual(event["before"], budget.receipt())
            budget = budget.charge(event["action"])
            self.assertEqual(event["after"], budget.receipt())
            self.assertEqual(event["service_credits"], FEES[event["action"]])
            self.assertAlmostEqual(event["amount"], event["service_cost"] + event["physical_cost"])
            self.assertGreaterEqual(event["physical_cost"], 0.)
        self.assertEqual(record["budget"], budget.receipt())
        self.assertEqual(budget.phase, "delivered")
        self.assertAlmostEqual(record["actual_cost"], math.fsum(event["amount"] for event in record["events"]))
        self.assertAlmostEqual(record["net_return"], record["observed_utility"] - record["actual_cost"])
        self.assertTrue(record["public_selector_snapshot_unchanged"])
        for name in ("parameter", "auxiliary", "source", "model_execution", "observer"):
            self.assertTrue(record[name + "_snapshot_unchanged"])
        self.assertFalse(any(action["policy_head_executed"] for action in record["actions"]))
        self.assertEqual(record["initial_rng_sha256"]["policy"], record["final_rng_sha256"]["policy"])
        for query in record["public_queries"]:
            self.assertEqual(query["state_before_sha256"], query["state_after_sha256"])
            self.assertEqual(query["rng_before_sha256"], query["rng_after_sha256"])
            self.assertEqual(query["service_credits"], 0)
            self.assertGreater(query["wall_seconds"], 0.)
            charged = next(event for event in record["events"]
                           if event["action"] == "control_failure" or event["details"].get("public_query_index") == query["index"])
            self.assertGreaterEqual(charged["wall_seconds"] + 1e-12, query["wall_seconds"])
            self.assertGreaterEqual(charged["cpu_seconds"] + 1e-12, query["cpu_seconds"])

    def assert_outputs(self, episode, name):
        self.assertIsNone(episode.record["failure"])
        reopened, hashes = read_bundle(self.directory / name / "outputs")
        self.assertEqual(hashes, episode.record["artifact_sha256"])
        self.assertEqual(len(hashes), 4)
        self.assertEqual(float(self.observer(reopened)), episode.record["observed_utility"])

    def test_initial_Q41_commits_once_and_matches_each_independent_fixed_path(self):
        schedule = ("image", "audio", "stop")
        policy = self.policy("initial_public_q41", static_schedules().index(schedule))
        initial_features, prefix_states = [], []
        for draw in range(2):
            plan = SampledSeedPlan(19, 29 + draw, 39, 49)
            name = f"online-{draw}"
            episode = self.execute(name, policy, plan)
            self.assert_settlement(episode); self.assert_outputs(episode, name)
            record = episode.record
            self.assertEqual(record["committed_actions"], list(schedule))
            self.assertEqual([action["selected_action"] for action in record["actions"]], list(schedule))
            self.assertEqual(len(record["public_queries"]), 1)
            self.assertEqual(record["public_queries"][0]["action_index"], 0)
            initial_features.append(record["public_queries"][0]["feature_sha256"])
            prefix_states.append(record["actions"][0]["after_state_sha256"])
            with torch.no_grad():
                fixed = execute_sampled(self.model, self.public, self.observer, self.directory / f"fixed-{draw}",
                    seed=19, source_id=2, initial_credits=140, horizon=2, strategy="fixed", fixed_actions=schedule,
                    sampled_seed_plan=plan, resource_observation="logical_zero")
            self.assertEqual(record["artifact_sha256"], fixed.record["artifact_sha256"])
            self.assertEqual(record["emitted_sample_sha256"], fixed.record["emitted_sample_sha256"])
            self.assertEqual(record["terminal_state_sha256"], fixed.record["terminal_state_sha256"])
        self.assertEqual(initial_features[0], initial_features[1])
        self.assertNotEqual(prefix_states[0], prefix_states[1])

    def test_paid_query_reads_actual_prefix_and_blind_view_removes_all_noise_descendants(self):
        feature_hashes = {"paid_prefix_innovation_q5": [], "paid_prefix_input_history_q5": []}
        for draw in range(2):
            plan = SampledSeedPlan(19, 29 + draw, 39, 49)
            with torch.no_grad():
                initial = self.model.encode(self.public)
                prefix, _ = self.model.advance(initial, "shared", self.public,
                    core_generator=torch.Generator().manual_seed(plan.prefix_core_seed))
                context = ControlContext(remaining=90 * UNIT, initial=140 * UNIT, horizon=2)
                innovation = self.model.features(prefix, context)
                original = self.model.features(initial, context)
                blind = innovation.clone()
                blind[:, :self.model.ordered_width] = original[:, :self.model.ordered_width]
                offset = self.model.ordered_width + self.model.public_width
                blind[:, offset:offset + 3] = original[:, offset:offset + 3]
            for arm in feature_hashes:
                name = f"{arm}-{draw}"
                episode = self.execute(name, self.policy(arm, 4), plan)
                self.assert_settlement(episode); self.assert_outputs(episode, name)
                query = episode.record["public_queries"][0]
                expected = blind if arm == "paid_prefix_input_history_q5" else innovation
                self.assertEqual(query["feature_sha256"], tensor_digest(expected[0]))
                self.assertEqual(query["state_before_sha256"], tensor_digest(prefix.tensors()))
                self.assertEqual(query["action_index"], 1)
                self.assertEqual(episode.record["actions"][0]["selected_action"], "shared")
                self.assertEqual(episode.record["committed_actions"], ["shared", "text", "stop"])
                feature_hashes[arm].append(query["feature_sha256"])
        self.assertEqual(*feature_hashes["paid_prefix_input_history_q5"])
        self.assertNotEqual(*feature_hashes["paid_prefix_innovation_q5"])

    def test_no_hidden_queries_for_static_STOP_and_no_private_target_in_query_API(self):
        for arm in ("stop0", "global_fixed"):
            episode = self.execute(arm, self.policy(arm))
            self.assert_settlement(episode); self.assert_outputs(episode, arm)
            self.assertEqual(episode.record["public_queries"], [])
        self.assertEqual(list(inspect.signature(OnlinePortfolioPolicyV4.query).parameters), ["self", "public_features"])
        policy = self.policy("initial_public_q41", 1)
        first = self.execute("original-target", policy)
        altered = {name: value.clone() for name, value in self.target.items()}
        altered["image"] = 1. - altered["image"]
        second_observer = RestorationObserver(altered, namespace="closure-v4-online-runtime-qualification", source_id=2)
        with torch.no_grad():
            second = execute_portfolio(self.model, self.public, second_observer, self.directory / "changed-target",
                selector=policy, seed=19, source_id=2, sampled_seed_plan=SampledSeedPlan(19, 29, 39, 49))
        self.assertEqual(first.record["public_queries"][0]["choice"], second.record["public_queries"][0]["choice"])
        self.assertEqual(first.record["artifact_sha256"], second.record["artifact_sha256"])
        self.assertNotEqual(first.record["observer_snapshot_sha256"], second.record["observer_snapshot_sha256"])

    def test_invalid_profile_or_generator_binding_fails_before_an_episode_directory(self):
        policy = self.policy("stop0")
        for name, args in (("wrong-budget", {"initial_credits": 65}), ("wrong-horizon", {"horizon": 1})):
            with self.assertRaises(ValueError):
                self.execute(name, policy, **args)
            self.assertFalse((self.directory / name).exists())
        wrong = OnlinePortfolioPolicyV4("stop0", "a" * 64, "b" * 64)
        with self.assertRaises(ValueError):
            self.execute("wrong-model", wrong)
        self.assertFalse((self.directory / "wrong-model").exists())

    def test_query_and_late_observer_faults_retain_work_fees_and_failure_mass(self):
        for fault in ("before_query", "after_query", "after_readback"):
            episode = self.execute(fault, self.policy("paid_prefix_innovation_q5", 1), declared_fault=fault)
            self.assert_settlement(episode)
            self.assertTrue(episode.record["declared_fault_triggered"])
            self.assertIsNotNone(episode.record["failure"])
            self.assertEqual(episode.record["observed_utility"], -1.)
            self.assertLess(episode.record["net_return"], -1.)
            self.assertEqual(len(episode.record["artifact_sha256"]), 4 if fault == "after_readback" else 0)
            expected = 130 if fault == "after_readback" else 105
            self.assertEqual(episode.record["budget"]["spent_service_credits"], expected)

    def test_complete_small_grid_retains_every_arm_and_core_fixture(self):
        records = []
        for mode in ("dual", "ordinary"):
            for model_seed in (17, 29):
                torch.manual_seed(model_seed)
                self.model = SampledJointGeneratorV3(width=2, mode=mode, observation="full_public").eval()
                policies = {arm: self.policy(arm, 1) for arm in ARMS}
                for prefix in range(2):
                    for future in range(2):
                        plan = SampledSeedPlan(19, 29 + prefix, 39 + future, 49 + future)
                        for arm in ARMS:
                            name = f"{mode}-{model_seed}-{prefix}-{future}-{arm}"
                            episode = self.execute(name, policies[arm], plan)
                            self.assert_settlement(episode); self.assert_outputs(episode, name)
                            self.assertEqual(len(episode.record["public_queries"]), int(arm not in {"stop0", "global_fixed"}))
                            records.append(episode.record)
        self.assertEqual(len(records), 80)
        self.assertEqual(sum(len(record["artifact_sha256"]) for record in records), 320)
        self.assertEqual(sum(record["failure"] is not None for record in records), 0)


if __name__ == "__main__":
    unittest.main()
