"""Sampled recurrent law, explicit replay, masks and distribution gradients."""

import math
import unittest

import numpy as np
import torch

from .hepta_core import HeptaCore, STATE_FIELDS
from .sampled_hepta_core_v3 import SampledHeptaCore
from .sampled_hepta_kernel_v3 import Kernel, bridge_probability, killed_density, survival_quantile, terms


def noise_from_trace(trace):
    return [[{name: layer[name].clone() for name in ("gaussian", "uniform")}
             for layer in step] for step in trace]


def controlled_scalar_core():
    torch.manual_seed(317)
    core = SampledHeptaCore(1, mode="no_adaptation")
    layer = core.layers[0]
    with torch.no_grad():
        layer.drift_input.weight.zero_()
        layer.channel_gates.weight.zero_(); layer.channel_gates.bias.zero_()
        layer.content_input.weight.zero_(); layer.content_input.bias.fill_(math.atanh(.5))
        layer.content_state.weight.zero_(); layer.output.weight.fill_(.7)
    return core


def scalar_coefficients(core):
    layer = core.layers[0]
    return {"b": float((torch.nn.functional.softplus(layer.raw_boundary) + 1e-4).detach()),
        "sigma": float((torch.nn.functional.softplus(layer.raw_diffusion) + 1e-4).detach()),
        "mu": float(layer.drift_bias.detach()),
        "recovery": float((.5 * torch.nn.functional.softplus(layer.raw_recovery)).detach()),
        "regeneration": float((.5 * torch.nn.functional.softplus(layer.raw_regeneration)).detach())}


def branch_nodes(spec, count):
    nodes, weights = np.polynomial.legendre.leggauss(count)
    known = terms(spec)
    yield True, spec.reset, known["hit"], (spec.b + spec.s - spec.m) / spec.s, .5
    for u, weight in zip((nodes + 1) / 2, weights / 2, strict=True):
        y = survival_quantile(spec, float(u))["endpoint"]
        yield False, y, known["survival"] * float(weight), (y - spec.m) / spec.s, (1 + bridge_probability(spec, y)) / 2


def two_step_quadrature(coefficients, initial=.2, duration=.8, count=12):
    """A fixed conditional-uniform quadrature functional, not a tail certificate."""
    first = Kernel(x=initial, b=coefficients["b"],
        mu=coefficients["mu"] - coefficients["recovery"] * initial,
        sigma=coefficients["sigma"], dt=duration)
    paths = []
    for hit1, y1, mass1, z1, u1 in branch_nodes(first, count):
        second = Kernel(x=y1, b=coefficients["b"], sigma=coefficients["sigma"], dt=duration,
            mu=coefficients["mu"] - coefficients["recovery"] * y1 + coefficients["regeneration"] * int(hit1))
        for hit2, y2, mass2, z2, u2 in branch_nodes(second, count):
            paths.append({"weight": mass1 * mass2, "payoff": y2 ** 2 + .3 * int(hit2),
                          "gaussian": [z1, z2], "uniform": [u1, u2]})
    return math.fsum(path["weight"] * path["payoff"] for path in paths), paths


class SampledHeptaCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_parameters_match_the_old_profile_without_migrating_its_state(self):
        torch.manual_seed(42); mean = HeptaCore(3, depth=2).double()
        torch.manual_seed(42); sampled = SampledHeptaCore(3, depth=2)
        self.assertEqual(set(mean.state_dict()), set(sampled.state_dict()))
        for name, value in mean.state_dict().items():
            self.assertTrue(torch.equal(value, sampled.state_dict()[name]), name)
        state = sampled.initial_state(1)
        state[0]["event"].fill_(.2)
        with self.assertRaises(ValueError):
            sampled.step(torch.zeros(1, 3, dtype=torch.float64), state,
                         generator=torch.Generator().manual_seed(3))

    def test_complete_multistep_replay_is_exact_and_does_not_consume_global_rng(self):
        x = torch.linspace(-.3, .3, 36, dtype=torch.float64).reshape(4, 3, 3)
        for mode in ("dual", "single", "no_adaptation", "ordinary"):
            torch.manual_seed(19); core = SampledHeptaCore(3, depth=2, mode=mode)
            initial = core.initial_state(4)
            global_before = torch.random.get_rng_state().clone()
            output, state, aux = core(x, .8, initial, generator=torch.Generator().manual_seed(23))
            self.assertTrue(torch.equal(global_before, torch.random.get_rng_state()))
            replayed, replay_state, replay_aux = core(x, .8, initial, innovations=noise_from_trace(aux["trace"]))
            self.assertTrue(torch.equal(output, replayed))
            self.assertTrue(torch.equal(aux["kernel_log_mass"], replay_aux["kernel_log_mass"]))
            for expected, actual in zip(state, replay_state, strict=True):
                for name in STATE_FIELDS:
                    self.assertTrue(torch.equal(expected[name], actual[name]))
            self.assertTrue(all(bool(((r["event"] == 0) | (r["event"] == 1)).all()) for r in state))

    def test_zero_duration_preserves_state_noise_and_execution_mask_gradient(self):
        core = SampledHeptaCore(2, depth=2)
        initial = core.initial_state(3)
        for state in initial:
            state["content"].fill_(.2); state["event"][:, 0].fill_(1.)
        rng = torch.Generator().manual_seed(9); before = rng.get_state().clone()
        duration = torch.zeros(3, dtype=torch.float64, requires_grad=True)
        output, state, aux = core.step(torch.zeros(3, 2, dtype=torch.float64), initial, duration, generator=rng)
        self.assertTrue(torch.equal(before, rng.get_state()))
        for expected, actual in zip(initial, state, strict=True):
            for name in STATE_FIELDS:
                self.assertTrue(torch.equal(expected[name], actual[name]))
        self.assertTrue(torch.equal(aux["kernel_log_mass"], torch.zeros(3, 2, dtype=torch.float64)))
        derivative, = torch.autograd.grad(output.sum(), duration)
        self.assertTrue(torch.equal(derivative, torch.zeros_like(duration)))

    def test_partial_execution_masks_consume_only_declared_active_innovations(self):
        core = SampledHeptaCore(2, depth=2)
        rng = torch.Generator().manual_seed(7); reference = torch.Generator().manual_seed(7)
        _, _, aux = core.step(torch.zeros(3, 2, dtype=torch.float64), core.initial_state(3),
                              torch.tensor([.8, 0., .8], dtype=torch.float64), generator=rng)
        for record in aux["trace"]:
            expected_z = torch.randn((2, 2), dtype=torch.float64, generator=reference)
            expected_u = torch.rand((2, 2), dtype=torch.float64, generator=reference)
            self.assertTrue(torch.equal(record["gaussian"][[0, 2]], expected_z))
            self.assertTrue(torch.equal(record["uniform"][[0, 2]], expected_u))
            self.assertTrue(torch.equal(record["gaussian"][1], torch.zeros(2, dtype=torch.float64)))
        self.assertTrue(torch.equal(rng.get_state(), reference.get_state()))

    def test_sampled_event_not_event_probability_drives_the_next_recurrence(self):
        core = controlled_scalar_core(); c = scalar_coefficients(core)
        inputs, initial = torch.zeros(2, 1, dtype=torch.float64), core.initial_state(2)
        noise = [{"gaussian": torch.tensor([[3.], [0.]], dtype=torch.float64),
                  "uniform": torch.tensor([[.5], [.9]], dtype=torch.float64)}]
        _, state, aux = core.step(inputs, initial, .8, innovations=noise)
        self.assertEqual(state[0]["event"].tolist(), [[1.], [0.]])
        self.assertTrue(bool(((aux["trace"][0]["event_probability"] > 0)
                             & (aux["trace"][0]["event_probability"] < 1)).all()))
        _, _, second = core.step(inputs, state, .8,
            innovations=[{"gaussian": torch.zeros_like(inputs), "uniform": torch.full_like(inputs, .9)}])
        expected = c["mu"] - c["recovery"] * state[0]["voltage"].detach() + c["regeneration"] * state[0]["event"]
        torch.testing.assert_close(second["trace"][0]["drift"], expected, atol=1e-14, rtol=0)

    def test_one_update_conditional_means_and_all_parameter_gradients_match_old_core(self):
        core = controlled_scalar_core()
        mean = HeptaCore(1, mode="no_adaptation").double(); mean.load_state_dict(core.state_dict())
        c = scalar_coefficients(core); initial_voltage, initial_content, duration = .2, .1, .8
        spec = Kernel(x=initial_voltage, b=c["b"], mu=c["mu"] - c["recovery"] * initial_voltage,
                      sigma=c["sigma"], dt=duration)
        nodes, weights = np.polynomial.legendre.leggauss(256)
        lo, hi = spec.m - 11 * spec.s, spec.b
        endpoints = lo + (nodes + 1) * (hi - lo) / 2
        masses = weights * (hi - lo) / 2 * np.asarray([killed_density(spec, float(y)) for y in endpoints])
        z = torch.tensor(np.r_[(endpoints - spec.m) / spec.s, (spec.b + spec.s - spec.m) / spec.s], dtype=torch.float64)[:, None]
        u = torch.tensor([(1 + bridge_probability(spec, float(y))) / 2 for y in endpoints] + [.5], dtype=torch.float64)[:, None]
        q = torch.tensor(np.r_[masses, terms(spec)["hit"]], dtype=torch.float64)
        inputs = torch.zeros(len(q), 1, dtype=torch.float64)
        initial = core.initial_state(len(q)); initial[0]["voltage"].fill_(initial_voltage); initial[0]["content"].fill_(initial_content)
        output, state, aux = core.step(inputs, initial, duration, innovations=[{"gaussian": z, "uniform": u}])
        payoff = output[:, 0] + .5 * state[0]["voltage"][:, 0] + .3 * state[0]["event"][:, 0]
        (q * (payoff + payoff.detach() * aux["kernel_log_mass"].sum(-1))).sum().backward()
        reference = mean.initial_state(1); reference[0]["voltage"].fill_(initial_voltage); reference[0]["content"].fill_(initial_content)
        old_output, old_state, _ = mean.step(torch.zeros(1, 1, dtype=torch.float64), reference, duration)
        old_value = old_output[0, 0] + .5 * old_state[0]["voltage"][0, 0] + .3 * old_state[0]["event"][0, 0]
        old_value.backward()
        self.assertAlmostEqual(float((q * payoff.detach()).sum()), float(old_value.detach()), delta=2e-12)
        for (name, parameter), (old_name, old_parameter) in zip(core.named_parameters(), mean.named_parameters(), strict=True):
            self.assertEqual(name, old_name)
            if parameter.grad is None or old_parameter.grad is None:
                self.assertIsNone(parameter.grad); self.assertIsNone(old_parameter.grad)
            else:
                torch.testing.assert_close(parameter.grad, old_parameter.grad, atol=3e-9, rtol=0, msg=name)

    def test_two_step_shared_barrier_gradient_matches_independent_quadrature_derivative(self):
        core = controlled_scalar_core(); coefficients = scalar_coefficients(core)
        expected, paths = two_step_quadrature(coefficients)
        count = len(paths)
        innovations = [[{name: torch.tensor([[p[name][time_index]] for p in paths], dtype=torch.float64)
                         for name in ("gaussian", "uniform")}] for time_index in range(2)]
        initial = core.initial_state(count); initial[0]["voltage"].fill_(.2)
        _, state, aux = core(torch.zeros(count, 2, 1, dtype=torch.float64), .8, initial, innovations=innovations)
        payoff = state[0]["voltage"][:, 0].square() + .3 * state[0]["event"][:, 0]
        weights = torch.tensor([p["weight"] for p in paths], dtype=torch.float64)
        objective = (weights * (payoff + payoff.detach() * aux["kernel_log_mass"].sum((1, 2)))).sum()
        gradient, = torch.autograd.grad(objective, core.layers[0].raw_boundary)
        self.assertAlmostEqual(float((weights * payoff.detach()).sum()), expected, delta=2e-12)
        raw = float(core.layers[0].raw_boundary.detach()); step = 1e-5
        values = [two_step_quadrature({**coefficients, "b": math.log1p(math.exp(raw + sign * step)) + 1e-4})[0]
                  for sign in (-1, 1)]
        self.assertAlmostEqual(float(gradient), (values[1] - values[0]) / (2 * step), delta=1e-7)

    def test_missing_or_invalid_replay_law_fails_without_a_hidden_rng(self):
        core = SampledHeptaCore(1); x = torch.zeros(1, 1, dtype=torch.float64); state = core.initial_state(1)
        with self.assertRaises(ValueError):
            core.step(x, state)
        with self.assertRaises(ValueError):
            core.step(x.float(), state, generator=torch.Generator())
        noise = [{"gaussian": torch.zeros_like(x), "uniform": torch.full_like(x, .5)}]
        with self.assertRaises(ValueError):
            core.step(x, state, generator=torch.Generator(), innovations=noise)
        with self.assertRaises(ValueError):
            core.step(x, state, 0., innovations=noise)
        noise[0]["uniform"].fill_(1.)
        with self.assertRaises(ValueError):
            core.step(x, state, innovations=noise)


if __name__ == "__main__":
    unittest.main()
