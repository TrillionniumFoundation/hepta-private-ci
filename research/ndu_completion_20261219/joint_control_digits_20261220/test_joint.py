"""Independent algebra, gradient and executed-path checks; no dataset/training."""

import argparse
import hashlib
import json
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import torch
from torch import nn

import model

METRICS = {}


def fixture():
    with torch.random.fork_rng():
        torch.manual_seed(486421)
        net = model.JointDigitsModel().double()
    generator = torch.Generator().manual_seed(10131)
    x = torch.rand((2, 128), generator=generator, dtype=torch.float64)
    target = torch.rand((2, 64), generator=generator, dtype=torch.float64)
    return net, x, target, torch.tensor([2, 7])


def flatten(leaves):
    return {key: torch.cat([leaf[key] for leaf in leaves], dim=1)
            for key in ("mass", "image", "token")}


def external_reward(leaves, target, label):
    values = flatten(leaves)
    weight = 1.0 + 3.0 * target[:, None, :]
    error = ((values["image"] - target[:, None, :]).square() * weight).sum(-1)
    reward = (values["token"] == label[:, None]) * (1.0 - error / weight.sum(-1))
    costs = torch.cat([torch.full_like(leaf["mass"], 0.05 * leaf["macs"] / 10000)
                       for leaf in leaves], dim=1)
    return values["mass"], reward, costs


class JointControlChecks(unittest.TestCase):
    def test_constant_model_closed_form(self):
        """Five-route analytic law, independent of the recursive enumerator."""
        net, x, target, label = fixture()
        with torch.no_grad():
            for parameter in net.parameters():
                parameter.zero_()
            draft_text = torch.linspace(-0.8, 0.9, 10, dtype=x.dtype)
            refine_text = torch.linspace(0.6, -0.3, 10, dtype=x.dtype)
            draft_image = torch.linspace(-0.5, 0.7, 64, dtype=x.dtype)
            refine_image = torch.linspace(0.3, -0.2, 64, dtype=x.dtype)
            actor = torch.tensor([0.2, -0.4, 0.5], dtype=x.dtype)
            net.text_head.bias.copy_(draft_text)
            net.text_refiner[-1].bias.copy_(refine_text)
            net.image_head.bias.copy_(draft_image)
            net.image_refiner[-1].bias.copy_(refine_image)
            net.actor[-1].bias.copy_(actor)
        root = actor.exp() / actor.exp().sum()
        after_t = actor[[0, 2]].exp() / actor[[0, 2]].exp().sum()
        after_i = actor[[0, 1]].exp() / actor[[0, 1]].exp().sum()
        route_mass = {"": root[0], "T": root[1] * after_t[0],
                      "TI": root[1] * after_t[1], "I": root[2] * after_i[0],
                      "IT": root[2] * after_i[1]}
        costs = {"": 7328, "T": 12064, "TI": 16992, "I": 13792, "IT": 16992}
        p0 = draft_text.exp() / draft_text.exp().sum()
        p1 = (draft_text + refine_text).exp()
        p1 = p1 / p1.sum()
        expected = x.new_zeros(len(x))
        max_error = 0.0
        for leaf in net.outcomes(x):
            route = leaf["route"]
            img = (draft_image + (refine_image if "I" in route else 0)).sigmoid()
            weight = 1.0 + 3.0 * target
            quality = 1.0 - (weight * (img - target).square()).sum(-1) / weight.sum(-1)
            accuracy = (p1 if "T" in route else p0)[label]
            expected += route_mass[route] * (quality * accuracy - 0.05 * costs[route] / 10000)
            observed = leaf["mass"].sum(-1)
            max_error = max(max_error, float((observed - route_mass[route]).abs().max()))
            torch.testing.assert_close(observed, route_mass[route].expand_as(observed),
                                       rtol=1e-12, atol=1e-12)
            torch.testing.assert_close(leaf["image"], img.expand_as(leaf["image"]),
                                       rtol=1e-12, atol=1e-12)
            self.assertEqual(leaf["macs"], costs[route])
        observed = net.losses(x, target, label)["utility"]
        torch.testing.assert_close(observed, expected.mean(), rtol=1e-12, atol=1e-12)
        METRICS["constant_model"] = {"route_mass_max_error": max_error,
                                     "utility_error": float((observed - expected.mean()).abs())}

    def test_probability_and_budget(self):
        net, x, _, _ = fixture()
        full = net.outcomes(x)
        self.assertEqual(sum(leaf["mass"].shape[1] for leaf in full), 320)
        self.assertEqual({leaf["route"] for leaf in full}, {"", "T", "TI", "I", "IT"})
        budgets = [7328, 12063, 12064, 13791, 13792, 16991, 16992, 18000]
        maximum_error = 0.0
        for budget in budgets:
            net.budget = budget
            for policy in ("learned", "uniform"):
                leaves = net.outcomes(x, policy=policy)
                mass = flatten(leaves)["mass"]
                self.assertTrue(bool(torch.isfinite(mass).all() and (mass >= 0).all()))
                maximum_error = max(maximum_error, float((mass.sum(-1) - 1).abs().max()))
                torch.testing.assert_close(mass.sum(-1), torch.ones_like(mass[:, 0]),
                                           rtol=1e-12, atol=1e-12)
                for leaf in leaves:
                    self.assertLessEqual(leaf["macs"], budget)
                    torch.testing.assert_close(leaf["base_mass"].sum(-1),
                                               torch.ones_like(mass[:, 0]), rtol=1e-12, atol=1e-12)
                    self.assertTrue(bool((leaf["image"] >= 0).all() and (leaf["image"] <= 1).all()))
        METRICS["probability_budget"] = {"budgets": budgets, "full_budget_leaves": 320,
                                         "maximum_probability_error": maximum_error}

    def test_shared_encoder_gradient_decomposition(self):
        net, x, target, label = fixture()
        mass, reward, costs = external_reward(net.outcomes(x), target, label)
        full = (mass * (reward - costs)).sum(-1).mean()
        probability_term = (mass * (reward - costs).detach()).sum(-1).mean()
        payload_term = (mass.detach() * reward).sum(-1).mean()
        parameters = tuple(net.encoder.parameters())
        total = torch.autograd.grad(full, parameters, retain_graph=True)
        distribution = torch.autograd.grad(probability_term, parameters, retain_graph=True)
        payload = torch.autograd.grad(payload_term, parameters)
        maximum_error = max(float((a - b - c).abs().max())
                            for a, b, c in zip(total, distribution, payload))
        distribution_norm = float(torch.cat([g.flatten() for g in distribution]).norm())
        payload_norm = float(torch.cat([g.flatten() for g in payload]).norm())
        self.assertGreater(distribution_norm, 1e-8)
        self.assertGreater(payload_norm, 1e-8)
        for a, b, c in zip(total, distribution, payload):
            torch.testing.assert_close(a, b + c, rtol=1e-10, atol=1e-12)
        torch.testing.assert_close(full, net.losses(x, target, label)["utility"],
                                   rtol=1e-12, atol=1e-12)
        METRICS["shared_encoder_gradient"] = {"maximum_decomposition_error": maximum_error,
                                                "probability_norm": distribution_norm,
                                                "payload_norm": payload_norm}

    def test_double_finite_difference_across_modules(self):
        net, x, target, label = fixture()
        names = ("encoder.0.weight", "encoder.2.bias", "text_head.weight", "image_head.bias",
                 "text_refiner.0.weight", "text_refiner.2.bias", "image_refiner.0.weight",
                 "image_refiner.2.bias", "actor.0.weight", "actor.2.bias")
        parameters = dict(net.named_parameters())
        analytic = torch.autograd.grad(net.losses(x, target, label)["utility"],
                                       tuple(parameters[name] for name in names))
        checks, epsilon = [], 2e-5
        for name, derivative in zip(names, analytic):
            parameter = parameters[name]
            index = int(derivative.abs().argmax())
            original = float(parameter.flatten()[index].detach())
            try:
                with torch.no_grad():
                    parameter.flatten()[index] = original + epsilon
                    plus = float(net.losses(x, target, label)["utility"])
                    parameter.flatten()[index] = original - epsilon
                    minus = float(net.losses(x, target, label)["utility"])
            finally:
                with torch.no_grad():
                    parameter.flatten()[index] = original
            finite, exact = (plus - minus) / (2 * epsilon), float(derivative.flatten()[index])
            error = abs(finite - exact)
            self.assertLessEqual(error, 2e-8 + 2e-5 * abs(exact), msg=name)
            checks.append({"parameter": name, "flat_index": index, "analytic": exact,
                           "finite_difference": finite, "absolute_error": error})
        METRICS["finite_difference"] = {"epsilon": epsilon, "coordinates": checks,
                                         "maximum_absolute_error": max(c["absolute_error"] for c in checks)}

    def test_executed_mac_accounting(self):
        priorities = {"": [3.0, 2.0, 1.0], "T": [2.0, 3.0, 1.0],
                      "TI": [1.0, 3.0, 2.0], "I": [2.0, 1.0, 3.0],
                      "IT": [1.0, 2.0, 3.0]}
        observations = []
        for route, scores in priorities.items():
            for static in (False, True):
                net, x, _, _ = fixture()
                with torch.no_grad():
                    for parameter in net.actor.parameters():
                        parameter.zero_()
                    net.actor[-1].bias.copy_(torch.tensor(scores, dtype=x.dtype))
                calls, handles = [], []
                for name, layer in net.named_modules():
                    if isinstance(layer, nn.Linear):
                        def hook(module, args, output, layer_name=name):
                            rows = args[0].numel() // module.in_features
                            calls.append((layer_name, rows * module.in_features * module.out_features))
                        handles.append(layer.register_forward_hook(hook))
                try:
                    result = net.sampled_rollout(x[:1], torch.Generator().manual_seed(902),
                                                 greedy=True, static_route=route if static else None)
                finally:
                    for handle in handles:
                        handle.remove()
                observed_macs = sum(cost for _, cost in calls)
                self.assertEqual(result["route"], route)
                self.assertEqual(result["macs"], observed_macs)
                self.assertLessEqual(observed_macs, net.budget)
                actor_calls = sum(name == "actor.0" for name, _ in calls)
                self.assertEqual(actor_calls, 0 if static else (1 if route == "" else 2))
                self.assertEqual(sum(name == "text_refiner.0" for name, _ in calls), int("T" in route))
                self.assertEqual(sum(name == "image_refiner.0" for name, _ in calls), int("I" in route))
                observations.append({"route": route, "static": static,
                                     "observed_linear_macs": observed_macs, "actor_calls": actor_calls})
        METRICS["executed_macs"] = observations

    def test_stop_preserves_existing_payload(self):
        net, x, _, _ = fixture()
        with torch.no_grad():
            for parameter in net.actor.parameters():
                parameter.zero_()
            net.actor[-1].bias[0] = 10.0
        draft = []
        handle = net.image_head.register_forward_hook(lambda module, args, output: draft.append(output.clone()))
        original = torch.multinomial
        with patch("torch.multinomial", wraps=original) as samples:
            try:
                output = net.sampled_rollout(x[:1], torch.Generator().manual_seed(317), greedy=True)
            finally:
                handle.remove()
        self.assertEqual(samples.call_count, 1)
        self.assertEqual(len(draft), 1)
        self.assertEqual(output["route"], "")
        self.assertEqual(output["token"], output["trace"][0]["token"])
        self.assertTrue(torch.equal(output["image"], draft[0].sigmoid()[0]))
        METRICS["stop_payload"] = {"categorical_samples": samples.call_count,
                                     "image_head_calls": len(draft), "pixels_bitwise_equal": True}

    def test_all_enumerated_leaves_match_actual_executor(self):
        """Replay every categorical path and multiply probabilities actually read."""
        net, x, _, _ = fixture()
        leaves = net.outcomes(x[:1])
        tested, probability_error, image_error = 0, 0.0, 0.0
        for leaf in leaves:
            route = leaf["route"]
            for initial in range(10):
                for final in (range(10) if "T" in route else (initial,)):
                    choices = [initial]
                    for action in route:
                        choices.append({"T": 1, "I": 2}[action])
                        if action == "T":
                            choices.append(final)
                    if len(route) < 2:
                        choices.append(0)
                    observed_probabilities = []

                    def fixed_sample(probabilities, count, **kwargs):
                        self.assertEqual(count, 1)
                        selected = choices.pop(0)
                        self.assertGreater(float(probabilities[0, selected]), 0.0)
                        observed_probabilities.append(float(probabilities[0, selected]))
                        return torch.tensor([[selected]], device=probabilities.device)

                    with patch("torch.multinomial", side_effect=fixed_sample):
                        actual = net.sampled_rollout(x[:1], torch.Generator().manual_seed(21))
                    self.assertEqual(choices, [])
                    index = initial * 10 + final if "T" in route else initial
                    product = 1.0
                    for probability in observed_probabilities:
                        product *= probability
                    expected_mass = float(leaf["mass"][0, index].detach())
                    probability_error = max(probability_error, abs(product - expected_mass))
                    image_error = max(image_error, float((actual["image"] - leaf["image"][0, index]).abs().max()))
                    self.assertAlmostEqual(product, expected_mass, places=12)
                    torch.testing.assert_close(actual["image"], leaf["image"][0, index], rtol=1e-12, atol=1e-12)
                    self.assertEqual(actual["route"], route)
                    self.assertEqual(actual["token"], final)
                    self.assertEqual(actual["macs"], leaf["macs"])
                    tested += 1
        self.assertEqual(tested, 320)
        METRICS["executor_equivalence"] = {"leaves_replayed": tested,
                                             "maximum_probability_error": probability_error,
                                             "maximum_pixel_error": image_error}

    def test_scoring_targets_do_not_enter_generation(self):
        net, x, target, label = fixture()
        before = net.outcomes(x)
        net.losses(x, 1.0 - target, (label + 3) % 10)
        after = net.outcomes(x)
        for first, second in zip(before, after):
            self.assertEqual(first["route"], second["route"])
            self.assertEqual(first["macs"], second["macs"])
            for key in ("mass", "base_mass", "image", "token"):
                self.assertTrue(torch.equal(first[key], second[key]), key)
        METRICS["scoring_isolation"] = {"target_change_preserves_all_generated_laws": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    arguments = parser.parse_args()
    torch.set_num_threads(1)
    start = time.monotonic()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(JointControlChecks)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if arguments.report is not None:
        payload = {"schema": "hepta.ndu.joint-digits.independent-checks.v1",
                   "passed": result.wasSuccessful(), "tests_run": result.testsRun,
                   "failures": [str(test) + "\n" + trace for test, trace in result.failures],
                   "errors": [str(test) + "\n" + trace for test, trace in result.errors],
                   "wall_seconds": time.monotonic() - start, "torch": torch.__version__,
                   "model_sha256": hashlib.sha256(Path(model.__file__).read_bytes()).hexdigest(),
                   "test_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   "scope": "synthetic numeric fixtures only; no training or real data evaluation",
                   "checks": METRICS}
        arguments.report.parent.mkdir(parents=True, exist_ok=True)
        with arguments.report.open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
    raise SystemExit(0 if result.wasSuccessful() else 1)
