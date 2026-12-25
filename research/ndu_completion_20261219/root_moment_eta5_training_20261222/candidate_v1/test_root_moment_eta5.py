"""Source-only regressions for the real model and fit loss; Root supplies the frozen runtime."""
import math
import time
import unittest

import numpy as np
import torch

import model as candidate
import parent_model
import train

MODE = "root_moment_eta5"
DTYPE = torch.float64


def tensor(value, grad=False):
    return torch.tensor(value, dtype=DTYPE, requires_grad=grad)


def root_loss(mass, rewards, costs):
    moments = candidate._root_moment_eta5(mass, rewards, costs)
    return train._training_loss({"utility": torch.zeros_like(moments), MODE: moments}, MODE)


def probabilities(logit):
    p = logit.sigmoid()
    return torch.stack((p, 1 - p)).reshape(1, 2)


def synthetic_arrays():
    generator = {}
    for index, (name, shape) in enumerate(candidate.GENERATOR_SHAPES.items()):
        values = ((np.arange(math.prod(shape), dtype=np.float64) + index) % 23 - 11) / 512
        generator[name] = values.reshape(shape)
    actor = {
        "standard_weight": ((np.arange(288, dtype=np.float64) % 13 - 6) / 256).reshape(96, 3),
        "standard_bias": np.array([-0.125, 0.0, 0.125], dtype=np.float64),
        "mean": np.zeros(96, dtype=np.float64), "scale": np.ones(96, dtype=np.float64),
    }
    x = np.concatenate((
        (np.arange(128, dtype=np.float64).reshape(2, 64) % 17) / 16,
        np.tile(np.arange(64, dtype=np.float64) % 2, (2, 1))), axis=1)
    target = (np.arange(128, dtype=np.float64).reshape(2, 64) % 17) / 16
    label = np.array([1, 7], dtype=np.int64)
    data = {"x": x.astype(np.float32), "target": target.astype(np.float32),
            "label": label, "id": np.array([0, 1], dtype=np.int64)}
    args = (torch.from_numpy(x), torch.from_numpy(target), torch.from_numpy(label))
    return generator, actor, args, data


class CountedModel(candidate.JointLowCost):
    """Count actual delegated calls; all tensor computation is the production implementation."""
    def __init__(self, generator, actor):
        super().__init__(generator, actor)
        self.tree_calls = self.reward_calls = 0
        self.last_rewards = None

    def tree(self, inputs):
        self.tree_calls += 1
        return super().tree(inputs)

    def flat_rewards(self, tree, target, label):
        self.reward_calls += 1
        self.last_rewards = super().flat_rewards(tree, target, label)
        return self.last_rewards


class RootMomentEta5Tests(unittest.TestCase):
    def close(self, observed, expected, *, relative=2e-12, absolute=2e-12):
        self.assertTrue(math.isfinite(observed) and math.isfinite(expected))
        self.assertTrue(math.isclose(observed, expected, rel_tol=relative, abs_tol=absolute),
                        (observed, expected))

    def derivative(self, function, point, expected):
        value = tensor(point, True)
        loss = function(value)
        derivative, = torch.autograd.grad(loss, value)
        self.close(float(derivative), expected)
        h = 1e-6
        difference = float(function(tensor(point + h)) - function(tensor(point - h))) / (2 * h)
        self.close(difference, expected, relative=2e-6, absolute=2e-9)
        return float(loss.detach()), float(derivative)

    def test_two_leaf_mean_increases_root_ce_decreases(self):
        a, b, point = 0.5, 0.25, 0.25
        mass, costs = tensor([[0.5, 0.5]]), tensor([0.0, 0.0])
        def rewards(value):
            return torch.stack((a + b * value + value, a + b * value - value)).reshape(1, 2)
        def moment(value):
            return root_loss(mass, rewards(value), costs)
        value = tensor(point, True)
        utility = (mass * rewards(value)).sum()
        ce = -moment(value).log() / 5
        du, = torch.autograd.grad(utility, value, retain_graph=True)
        dj, = torch.autograd.grad(ce, value)
        self.close(float(du), b)
        self.close(float(dj), b - math.tanh(5 * point))
        self.assertGreater(float(du), 0)
        self.assertLess(float(dj), 0)
        h = 1e-6
        before, after = rewards(tensor(point - h)), rewards(tensor(point + h))
        self.assertGreater(float((mass * after).sum()), float((mass * before).sum()))
        self.assertLess(float(-moment(tensor(point + h)).log() / 5),
                        float(-moment(tensor(point - h)).log() / 5))
        expected_dm = math.exp(-5 * (a + b * point)) * (
            -5 * b * math.cosh(5 * point) + 5 * math.sinh(5 * point))
        self.derivative(moment, point, expected_dm)

    def test_probability_parameter_gradient_and_difference(self):
        point = 0.3
        rewards, costs = tensor([[0.2, 0.8]]), tensor([0.0, 0.0])
        p = 1 / (1 + math.exp(-point))
        expected = p * (1 - p) * (math.exp(-1) - math.exp(-4))
        _, gradient = self.derivative(lambda z: root_loss(probabilities(z), rewards, costs),
                                      point, expected)
        self.assertNotEqual(gradient, 0)

    def test_reward_parameter_gradient_and_difference(self):
        mass, costs, point = tensor([[0.25, 0.75]]), tensor([0.0, 0.0]), 0.4
        def loss(value):
            rewards = torch.stack((value, value.new_tensor(0.7))).reshape(1, 2)
            return root_loss(mass, rewards, costs)
        expected = -5 * 0.25 * math.exp(-5 * point)
        _, gradient = self.derivative(loss, point, expected)
        self.assertLess(gradient, 0)

    def test_fixed_cost_contributes_through_probability_gradient(self):
        point, quality = -0.2, 0.5
        costs = tensor([6080.0, 14496.0])
        rewards = tensor([[quality, quality]])
        p = 1 / (1 + math.exp(-point))
        dp = p * (1 - p)
        c0, c1 = 6080.0, 14496.0
        expected = dp * (math.exp(-5 * (quality - candidate.FEE * c0)) -
                         math.exp(-5 * (quality - candidate.FEE * c1)))
        self.derivative(lambda z: root_loss(probabilities(z), rewards, costs), point, expected)
        value = tensor(point, True)
        mass = probabilities(value)
        cost = (mass * costs).sum()
        utility = (mass * rewards).sum() - candidate.FEE * cost
        dc, = torch.autograd.grad(cost, value, retain_graph=True)
        du, = torch.autograd.grad(utility, value)
        self.assertFalse(costs.requires_grad)
        self.close(float(dc), (c0 - c1) * dp)
        self.close(float(du), -candidate.FEE * float(dc))
        self.assertNotEqual(float(dc), 0)

    def test_sample_count_weighted_batches_equal_full_moment(self):
        costs = tensor([6080.0, 14496.0])
        offsets = tensor([-0.3, 0.2, 0.7, -0.1])
        quality = tensor([[0.1, 0.6], [0.2, 0.8], [0.7, 0.4], [0.3, 0.9]])
        def losses(value, selection):
            p = (value + offsets[selection]).sigmoid()
            mass = torch.stack((p, 1 - p), dim=-1)
            rewards = quality[selection] + value / 32
            return root_loss(mass, rewards, costs)
        value = tensor(0.15, True)
        full = losses(value, slice(None))
        first, rest = losses(value, slice(0, 1)), losses(value, slice(1, None))
        weighted = (first + 3 * rest) / 4
        self.close(float(full.detach()), float(weighted.detach()))
        gf, = torch.autograd.grad(full, value, retain_graph=True)
        gw, = torch.autograd.grad(weighted, value)
        self.close(float(gf), float(gw))
        self.assertFalse(math.isclose(float(((first + rest) / 2).detach()),
                                      float(full.detach()), rel_tol=1e-6, abs_tol=1e-9))
        # This checks arithmetic mean, not log(mean) or mean(log).
        moments = tensor([1.0, 4.0], True)
        selected = train._training_loss({"utility": tensor([8.0, 9.0]), MODE: moments}, MODE)
        self.assertEqual(float(selected.detach()), 2.5)
        derivative, = torch.autograd.grad(selected, moments)
        self.assertTrue(torch.equal(derivative, tensor([0.5, 0.5])))
        legacy = train._training_loss({"utility": tensor([8.0, 9.0]), MODE: moments}, "mean_utility")
        self.assertEqual(float(legacy), -8.5)

    def test_default_model_values_and_gradients_match_parent(self):
        generator, actor, args, _ = synthetic_arrays()
        cases = [(arm, arm == "static_T", False)
                 for arm in ("actor_only", "generator_only", "joint", "static_T")]
        cases.append(("joint", False, True))
        for arm, static, greedy in cases:
            with self.subTest(arm=arm, static=static, greedy=greedy):
                old = parent_model.JointLowCost(generator, actor)
                new = candidate.JointLowCost(generator, actor)
                old.set_arm(arm)
                new.set_arm(arm)
                before = old.objective(*args, static=static, greedy=greedy)
                after = new.objective(*args, static=static, greedy=greedy)
                self.assertEqual(set(before), set(after))
                for key in before:
                    self.assertTrue(torch.equal(before[key], after[key]), key)
                (-before["utility"].mean()).backward()
                train._training_loss(after, "mean_utility").backward()
                old_parameters, new_parameters = dict(old.named_parameters()), dict(new.named_parameters())
                self.assertEqual(set(old_parameters), set(new_parameters))
                for name, parameter in old_parameters.items():
                    observed = new_parameters[name]
                    self.assertTrue(torch.equal(parameter, observed), name)
                    if parameter.grad is None:
                        self.assertIsNone(observed.grad, name)
                    else:
                        self.assertIsNotNone(observed.grad, name)
                        self.assertTrue(torch.equal(parameter.grad, observed.grad), name)

    def test_root_mode_one_tree_and_independent_leaf_oracle(self):
        generator, actor, args, data = synthetic_arrays()
        model = CountedModel(generator, actor)
        model.set_arm("joint")
        outcome = model.objective(*args, objective_mode=MODE)
        self.assertEqual((model.tree_calls, model.reward_calls), (1, 1))
        self.assertEqual(tuple(outcome["mass"].shape), (2, 320))
        self.assertEqual(tuple(outcome[MODE].shape), (2,))
        p = outcome["mass"].detach().numpy()
        rewards = model.last_rewards.detach().numpy()
        costs = model.costs.detach().numpy()
        expected = [math.fsum(float(probability) * math.exp(-5 * (
                    float(reward) - candidate.FEE * float(cost)))
                    for probability, reward, cost in zip(row_p, row_r, costs))
                    for row_p, row_r in zip(p, rewards)]
        for observed, oracle in zip(outcome[MODE].detach().tolist(), expected):
            self.close(observed, oracle, relative=5e-13, absolute=5e-13)
        loss = train._training_loss(outcome, MODE)
        self.close(float(loss.detach()), math.fsum(expected) / len(expected))
        loss.backward()
        for parameter in (model.alpha, model.beta, model.theta["image_refiner__2__bias"]):
            self.assertIsNotNone(parameter.grad)
            self.assertTrue(bool(torch.isfinite(parameter.grad).all()))
        legacy = parent_model.JointLowCost(generator, actor).objective(*args)
        self.assertEqual(set(outcome) - {MODE}, set(legacy))
        for key in legacy:
            self.assertTrue(torch.equal(outcome[key], legacy[key]), key)
        arrays, summary = train.score_training(model, data, False, time.monotonic() + 10,
                                               objective_mode=MODE)
        self.assertEqual((model.tree_calls, model.reward_calls), (2, 2))
        self.assertTrue(np.array_equal(arrays[MODE], outcome[MODE].detach().numpy()))
        self.close(summary[MODE], math.fsum(expected) / len(expected))
        self.assertEqual(arrays["id"].tolist(), [0, 1])

    def test_explicit_mode_and_moment_admission(self):
        generator, actor, args, _ = synthetic_arrays()
        model = CountedModel(generator, actor)
        for kwargs in ({"objective_mode": "unknown"}, {"objective_mode": MODE, "static": True},
                       {"objective_mode": MODE, "greedy": True}):
            with self.assertRaises(ValueError):
                model.objective(*args, **kwargs)
        self.assertEqual((model.tree_calls, model.reward_calls), (0, 0))
        for bad in (tensor([]), tensor([0.0]), tensor([-1.0]), tensor([float("nan")]),
                    tensor([float("inf")]), tensor([[1.0]])):
            with self.assertRaisesRegex(ValueError, "Invalid root_moment_eta5 batch"):
                train._training_loss({"utility": torch.zeros_like(bad), MODE: bad}, MODE)
        with self.assertRaisesRegex(ValueError, "Unknown training objective mode"):
            train._training_loss({"utility": tensor([1.0])}, "unknown")
        # Admission must fail before args.output or any model/data access.
        with self.assertRaises(ValueError):
            train.fit(None, 0, "static_T", None, None, 0, objective_mode=MODE)
        with self.assertRaises(ValueError):
            train.fit(None, 0, "joint", None, None, 0, objective_mode="unknown")


if __name__ == "__main__":
    unittest.main(verbosity=2)
