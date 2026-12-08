"""Distributional checks, not fixed-original-noise gradcheck of the new graph."""

from dataclasses import replace
import math
import unittest

import numpy as np
import torch

from .sampled_hepta_kernel_v3 import (PARAMETERS, Kernel, bridge_probability,
    bridge_sample, killed_density, survival_quantile, terms)
from .sampled_hepta_torch_v3 import sample_interval
from .test_hepta_transport_stability_v3 import decimal_transport
from .hepta_core import reset_at_interval_end_mean


def parameters(spec, requires_grad=True):
    return [torch.tensor(getattr(spec, name), dtype=torch.float64, requires_grad=requires_grad)
            for name in PARAMETERS]


def fixed_draw(spec, gaussian, uniform):
    inputs = parameters(spec)
    sample = sample_interval(*inputs, gaussian=torch.as_tensor(gaussian, dtype=torch.float64),
                             uniform=torch.as_tensor(uniform, dtype=torch.float64))
    return inputs, sample


class SampledHeptaTorchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_forward_is_the_scalar_bridge_law_including_hit_endpoint_above_barrier(self):
        for spec in (Kernel(), Kernel(mu=-.4, reset=.15)):
            for z, u in ((-2., .7), (.1, .01), (.1, .9), (3., .999)):
                _, actual = fixed_draw(spec, z, u)
                expected = bridge_sample(spec, z, u)
                self.assertEqual(bool(actual.hit), expected["hit"])
                self.assertAlmostEqual(float(actual.voltage.detach()), expected["voltage"], places=14)
                self.assertAlmostEqual(float(actual.unreset_endpoint), expected["unreset_endpoint"], places=14)
                self.assertAlmostEqual(float(actual.conditional_bridge_probability),
                                       expected["conditional_hit_probability"], places=14)
                self.assertFalse(actual.unreset_endpoint.requires_grad)
                self.assertFalse(actual.conditional_bridge_probability.requires_grad)
                self.assertAlmostEqual(float(actual.hit_probability), terms(spec)["hit"], delta=2e-14)
                self.assertAlmostEqual(float(actual.survival_probability), terms(spec)["survival"], delta=2e-14)
                self.assertFalse(actual.hit_probability.requires_grad)

    def test_survivor_backward_matches_independent_inverse_cdf_finite_differences(self):
        spec = Kernel()
        for quantile in (.01, .3, .8, .999):
            reference = survival_quantile(spec, quantile)
            z = (reference["endpoint"] - spec.m) / spec.s
            p = bridge_probability(spec, reference["endpoint"])
            inputs, sample = fixed_draw(spec, z, (1 + p) / 2)
            self.assertFalse(bool(sample.hit))
            gradients = torch.autograd.grad(sample.voltage, inputs)
            for name, actual in zip(PARAMETERS, gradients, strict=True):
                step = 2e-5
                plus = survival_quantile(replace(spec, **{name: getattr(spec, name) + step}), quantile)["endpoint"]
                minus = survival_quantile(replace(spec, **{name: getattr(spec, name) - step}), quantile)["endpoint"]
                self.assertAlmostEqual(float(actual), (plus - minus) / (2 * step), delta=8e-6)
            # The installed distribution transport is not the original dY/dx=1.
            if quantile == .8:
                self.assertGreater(abs(float(gradients[0]) - 1.), .05)

    def test_hit_global_score_and_trainable_reset_are_separate_derivatives(self):
        spec = Kernel(reset=.15)
        inputs, sample = fixed_draw(spec, 3., .9)
        self.assertTrue(bool(sample.hit))
        voltage_grads = torch.autograd.grad(sample.voltage, inputs, retain_graph=True)
        score_grads = torch.autograd.grad(sample.log_hit_mass, inputs)
        known = terms(spec)
        for name, path, score in zip(PARAMETERS, voltage_grads, score_grads, strict=True):
            self.assertEqual(float(path), float(name == "reset"))
            self.assertAlmostEqual(float(score), known["hit_gradient"][name] / known["hit"], places=12)

    def test_actual_frozen_legacy_core_matches_scalar_one_step_moment_and_gradient(self):
        for spec in (Kernel(), Kernel(mu=-.4, reset=.15), Kernel(x=-.3, b=.8, sigma=1.2, dt=.4)):
            inputs = parameters(spec)
            mean, diagnostics = reset_at_interval_end_mean(*inputs[:5], reset=spec.reset)
            known = terms(spec)
            self.assertAlmostEqual(float(mean.detach()), known["mean"], delta=2e-13)
            self.assertAlmostEqual(float(diagnostics["cdf"].detach()), known["hit"], delta=2e-13)
            gradients = torch.autograd.grad(mean, inputs[:5])
            for name, actual in zip(PARAMETERS[:5], gradients, strict=True):
                self.assertAlmostEqual(float(actual), known["mean_gradient"][name], delta=3e-11)

    def _integrated_gradient(self, spec, power):
        # Independent Gauss-Legendre integration over the auxiliary survivor
        # density; one separate atom carries the complete global hit mass.
        nodes, weights = np.polynomial.legendre.leggauss(256)
        lo, hi = spec.m - 11 * spec.s, spec.b
        endpoints = lo + (nodes + 1) * (hi - lo) / 2
        masses = weights * (hi - lo) / 2 * np.asarray([killed_density(spec, y) for y in endpoints])
        zs = np.concatenate(((endpoints - spec.m) / spec.s, [(spec.b + spec.s - spec.m) / spec.s]))
        us = np.asarray([(1 + bridge_probability(spec, y)) / 2 for y in endpoints] + [.5])
        quadrature = torch.from_numpy(np.concatenate((masses, [terms(spec)["hit"]])))
        inputs, sample = fixed_draw(spec, zs, us)
        payoff = sample.voltage.pow(power) + .3 * sample.hit.to(sample.voltage.dtype)
        surrogate = payoff + payoff.detach() * sample.log_hit_mass
        gradients = torch.autograd.grad((quadrature * surrogate).sum(), inputs)
        expected_value = terms(spec)["mean" if power == 1 else "second_moment"] + .3 * terms(spec)["hit"]
        self.assertAlmostEqual(float((quadrature * payoff.detach()).sum()), expected_value, delta=3e-12)
        return dict(zip(PARAMETERS, map(float, gradients), strict=True))

    def test_integrated_mixed_autograd_recovers_exact_linear_and_quadratic_expectations(self):
        for spec in (Kernel(), Kernel(mu=-.4, reset=.15)):
            known = terms(spec)
            linear, quadratic = self._integrated_gradient(spec, 1), self._integrated_gradient(spec, 2)
            for name in PARAMETERS:
                expected = known["mean_gradient"][name] + .3 * known["hit_gradient"][name]
                self.assertAlmostEqual(linear[name], expected, delta=2e-10)
                step = 1e-5
                values = []
                for sign in (-1, 1):
                    changed = terms(replace(spec, **{name: getattr(spec, name) + sign * step}))
                    values.append(changed["second_moment"] + .3 * changed["hit"])
                self.assertAlmostEqual(quadratic[name], (values[1] - values[0]) / (2 * step), delta=1e-8)

    def test_invalid_noise_precision_domain_and_numerical_tail_fail_without_resampling(self):
        spec = Kernel(); inputs = parameters(spec)
        z, u = torch.tensor(.2, dtype=torch.float64), torch.tensor(.7, dtype=torch.float64)
        with self.assertRaises(ValueError):
            sample_interval(*(p.float() for p in inputs), gaussian=z.float(), uniform=u.float())
        with self.assertRaises(ValueError):
            sample_interval(*inputs, gaussian=z.requires_grad_(), uniform=u)
        with self.assertRaises(ValueError):
            fixed_draw(spec, .2, 1.)
        with self.assertRaises(ValueError):
            sample_interval(*parameters(spec)[:4], torch.tensor(0., dtype=torch.float64),
                            inputs[-1], gaussian=z.detach(), uniform=u)
        with self.assertRaises(FloatingPointError):
            fixed_draw(spec, -40., .5)
        with self.assertRaises(FloatingPointError):
            fixed_draw(Kernel(sigma=2., dt=1.), 1e308, .5)

    def test_near_barrier_backward_uses_bounded_transport_without_a_cdf_subtraction(self):
        spec = Kernel()
        for gap in (1e-4, 1e-6, 1e-8, 1e-10):
            endpoint = spec.b - gap * spec.s
            inputs, sample = fixed_draw(spec, (endpoint - spec.m) / spec.s,
                                       (1 + bridge_probability(spec, endpoint)) / 2)
            self.assertFalse(bool(sample.hit))
            self.assertIn(int(sample.transport_method), (1, 2))
            self.assertLessEqual(float(sample.transport_analytic_error.max()), 1e-9)
            reference = decimal_transport(spec, float(sample.unreset_endpoint))
            gradients = torch.autograd.grad(sample.voltage, inputs)
            for index, (name, actual) in enumerate(zip(PARAMETERS, gradients, strict=True)):
                self.assertLessEqual(abs(float(actual) - reference[name]),
                    float(sample.transport_analytic_error[index]) + 2e-12)

    def test_explicit_first_derivative_only_contract(self):
        inputs, sample = fixed_draw(Kernel(), .1, .9)
        first, = torch.autograd.grad(sample.voltage, inputs[0], create_graph=True)
        with self.assertRaises(RuntimeError):
            torch.autograd.grad(first, inputs[0])


if __name__ == "__main__":
    unittest.main()
