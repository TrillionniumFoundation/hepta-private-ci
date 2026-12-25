import copy
import itertools
from pathlib import Path
import unittest

import numpy as np
import torch

from dense_risk import dense_batch
from model import JointLowCost
from path_math import Work, score
from selected_paths import draft, forced_menu, rollout
from selected_risk import complete_zero_gradients, leaf_indices, oce_from_paths, selected_batch
from torch_objective import ConditionalCritic, log_mass, terminal_law


class SelectedRiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        root = Path(__file__).parent
        cls.generator_arrays = dict(np.load(root / "generator.npz", allow_pickle=False))
        cls.actor_arrays = dict(np.load(root / "actor.npz", allow_pickle=False))
        with np.load(root / "data.npz", allow_pickle=False) as source:
            cls.data = {name: torch.from_numpy(source[name][:32]).to(
                dtype=torch.int64 if name in ("id", "label") else torch.float64)
                for name in source.files}

    def model(self, balanced=False):
        model = JointLowCost(self.generator_arrays, self.actor_arrays)
        model.set_arm("joint")
        if balanced:
            with torch.no_grad():
                model.alpha.zero_()
                model.beta.zero_()
        return model

    def assert_tensor_close(self, actual, expected, tolerance=2e-11):
        self.assertEqual(actual.shape, expected.shape)
        self.assertTrue(torch.allclose(actual, expected, rtol=tolerance, atol=tolerance),
                        float((actual - expected).detach().abs().max()))

    def test_all_320_forced_rewards_probabilities_and_costs(self):
        selected, dense = self.model(), self.model()
        forced, metadata = forced_menu(2)
        inputs = self.data["x"][:2].repeat_interleave(320, 0)
        work = Work(selected)
        path = rollout(selected, draft(selected, inputs, work), work, mode="forced", forced=forced)
        rewards = score(path, self.data["target"][:2].repeat_interleave(320, 0),
                        self.data["label"][:2].repeat_interleave(320, 0))["value"]
        mass, reward, _ = terminal_law(dense, self.data["x"][:2], self.data["target"][:2],
                                     self.data["label"][:2])
        self.assert_tensor_close(rewards.reshape(2, 320), reward)
        self.assert_tensor_close(path["pi_logp"].reshape(2, 320), log_mass(mass))
        self.assertTrue(torch.equal(leaf_indices(path), metadata["leaf"]))
        self.assertTrue(torch.equal(path["inference_macs"], dense.costs.to(torch.int64).repeat(2)))

    def test_sequential_draws_and_rng_are_strongly_coupled(self):
        for balanced in (False, True):
            with self.subTest(balanced=balanced):
                selected, dense = self.model(balanced), self.model(balanced)
                streams = [torch.Generator().manual_seed(14731) for _ in range(2)]
                arguments = (self.data["x"], self.data["target"], self.data["label"], 4)
                actual = selected_batch(selected, *arguments, streams[0])
                reference = dense_batch(dense, *arguments, streams[1])
                self.assertTrue(torch.equal(actual["leaf"], reference["leaf"]))
                self.assertTrue(torch.equal(actual["route"], reference["route"]))
                self.assertTrue(torch.equal(streams[0].get_state(), streams[1].get_state()))
                self.assert_tensor_close(actual["reward"], reference["reward"])
                self.assert_tensor_close(actual["log_probability"], reference["log_probability"])
                self.assertTrue(torch.equal(actual["inference_macs"], reference["inference_macs"]))
                self.assertEqual(reference["forward_macs"], 646432 * len(self.data["x"]))
                expected = 5792 * len(self.data["x"]) + int((actual["inference_macs"] - 5792).sum())
                self.assertEqual(actual["forward_macs"], expected)
                self.assertLess(actual["forward_macs"], reference["forward_macs"])
                if balanced:
                    self.assertEqual(set(actual["route"].flatten().tolist()), set(range(5)))

    def test_all_model_and_critic_gradients_match(self):
        torch.manual_seed(945)
        selected, dense = self.model(True), self.model(True)
        critics = [ConditionalCritic().to(dtype=torch.float64)]
        critics.append(copy.deepcopy(critics[0]))
        records = []
        for model, critic, backend in zip((selected, dense), critics, (selected_batch, dense_batch)):
            batch = backend(model, self.data["x"], self.data["target"], self.data["label"],
                            4, torch.Generator().manual_seed(592))
            losses = oce_from_paths(batch["reward"], batch["log_probability"], critic(self.data["x"]))
            sum(losses).backward()
            parameters = list(model.parameters()) + list(critic.parameters())
            complete_zero_gradients(parameters)
            records.append([parameter.grad.detach().clone() for parameter in parameters])
        for actual, expected in zip(*records):
            self.assert_tensor_close(actual, expected)

    def test_selected_hot_path_never_calls_full_tree(self):
        model = self.model()
        def forbidden(*args, **kwargs):
            raise AssertionError("Full tree entered selected hot path")
        model.tree = forbidden
        model.action_probabilities = forbidden
        batch = selected_batch(model, self.data["x"], self.data["target"], self.data["label"],
                               4, torch.Generator().manual_seed(114))
        self.assertEqual(batch["full_tree_calls"], 0)
        encoder_calls = [row for row in batch["calls"] if row["layer"] == "encoder.0"]
        self.assertEqual(len(encoder_calls), 1)
        self.assertEqual(encoder_calls[0]["rows"], len(self.data["x"]))

    def test_targets_cannot_change_sampled_history(self):
        model = self.model(True)
        records = []
        for target, label in ((self.data["target"], self.data["label"]),
                              (1 - self.data["target"], (self.data["label"] + 1) % 10)):
            records.append(selected_batch(model, self.data["x"], target, label, 4,
                                          torch.Generator().manual_seed(113)))
        self.assertTrue(torch.equal(records[0]["leaf"], records[1]["leaf"]))
        self.assertTrue(torch.equal(records[0]["log_probability"], records[1]["log_probability"]))
        self.assertFalse(torch.equal(records[0]["reward"], records[1]["reward"]))

    def test_iid_leave_one_out_unbiased_with_shared_reward_probability_parameter(self):
        parameter = torch.tensor(0.17, dtype=torch.float64, requires_grad=True)
        critic = torch.tensor([0.31], dtype=torch.float64, requires_grad=True)
        logits = torch.stack((parameter, -0.7 * parameter, 0.4 * parameter))
        probability = logits.softmax(-1)
        reward = torch.stack((parameter.square(), 0.8 - parameter, 0.2 + 0.3 * parameter))
        exact = -(critic - (probability * (-5 * (reward - critic)).expm1()).sum() / 5)
        expected = torch.autograd.grad(exact, (parameter, critic), retain_graph=True)
        model_total, critic_total = parameter * 0, critic * 0
        for first, second in itertools.product(range(3), repeat=2):
            indices = torch.tensor((first, second), dtype=torch.int64)
            losses = oce_from_paths(reward[indices][None], logits.log_softmax(-1)[indices][None], critic)
            joint = (probability[first] * probability[second]).detach()
            model_total = model_total + joint * losses[0]
            critic_total = critic_total + joint * losses[1]
        actual = (torch.autograd.grad(model_total, parameter, retain_graph=True)[0],
                  torch.autograd.grad(critic_total, critic)[0])
        for observed, reference in zip(actual, expected):
            self.assert_tensor_close(observed, reference)

    def test_zero_completion_preserves_adam_state_for_unvisited_refiners(self):
        models = [self.model(), self.model()]
        optimizers = [torch.optim.Adam(model.parameters(), lr=1e-4, foreach=False, fused=False)
                      for model in models]
        for model, optimizer in zip(models, optimizers):
            for parameter in model.parameters():
                parameter.grad = torch.full_like(parameter, 0.25)
            optimizer.step()
            optimizer.zero_grad(set_to_none=True)
        inputs, targets, labels = (self.data[name][:2] for name in ("x", "target", "label"))
        forced = dict(initial=torch.zeros(2, dtype=torch.int64),
                      actions=torch.tensor(((0, -1), (0, -1))), text=torch.full((2,), -1))
        work = Work(models[0])
        path = rollout(models[0], draft(models[0], inputs, work), work, mode="forced", forced=forced)
        actual = (score(path, targets, labels)["value"][:, None], path["pi_logp"][:, None])
        mass, reward, _ = terminal_law(models[1], inputs, targets, labels)
        reference = (reward[:, :1], log_mass(mass)[:, :1])
        missing = []
        for model, optimizer, (values, log_probability) in zip(models, optimizers, (actual, reference)):
            loss, _ = oce_from_paths(values, log_probability, torch.full((2,), 0.3, dtype=torch.float64))
            loss.backward()
            missing.append(complete_zero_gradients(model.parameters()))
            optimizer.step()
        self.assertGreater(missing[0], missing[1])
        for parameters in zip(*(model.parameters() for model in models)):
            self.assert_tensor_close(*parameters)
            states = [optimizer.state[parameter] for optimizer, parameter in zip(optimizers, parameters)]
            for name in ("step", "exp_avg", "exp_avg_sq"):
                self.assert_tensor_close(states[0][name], states[1][name])

    def test_invalid_oce_inputs_fail_closed(self):
        reward = torch.ones((2, 3), dtype=torch.float64)
        critic = torch.ones(2, dtype=torch.float64)
        for gamma in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                oce_from_paths(reward, reward, critic, gamma)
        with self.assertRaises(ValueError):
            oce_from_paths(reward, reward[:, :1], critic)
        with self.assertRaises(ValueError):
            oce_from_paths(reward, reward, critic[:, None])
        with self.assertRaises(ValueError):
            oce_from_paths(reward.float(), reward, critic)


if __name__ == "__main__":
    unittest.main()
