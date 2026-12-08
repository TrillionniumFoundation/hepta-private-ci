"""Analytic identities and quadrature/finite-difference checks, no MC L2 claim."""

from dataclasses import replace
import math
import unittest

from .sampled_hepta_kernel_v3 import (
    PARAMETERS, Kernel, Phi, barrier_second_moment_lower_bound, bridge_probability,
    bridge_sample, conditional_bridge_gradient, endpoint_density, joint_log_density,
    joint_score, killed_cdf_gradient, killed_density, phi,
    reparameterized_hit_score, split_hit_sample, survival_quantile, survival_transport_gradient, terms,
)


def simpson_vector(function, lower, upper, panels=4096):
    if panels % 2:
        raise ValueError("Simpson panel count must be even")
    step = (upper - lower) / panels
    rows = [function(lower + i * step) for i in range(panels + 1)]
    return tuple(step / 3 * math.fsum((1 if i in (0, panels) else 4 if i % 2 else 2) * row[j]
                                    for i, row in enumerate(rows)) for j in range(len(rows[0])))


class SampledHeptaKernelTests(unittest.TestCase):
    def test_bridge_killed_density_and_two_moments(self):
        for spec in (Kernel(), Kernel(mu=-.4, reset=-.2), Kernel(x=-.3, b=.8, sigma=1.2, dt=.4)):
            known = terms(spec)
            for y in (-2., -.3, .2, spec.b - .01):
                reflected = phi((y - spec.m - 2 * spec.d) / spec.s) / spec.s
                self.assertAlmostEqual(killed_density(spec, y),
                                       endpoint_density(spec, y) - known["image_multiplier"] * reflected, places=14)
            mass, first, second = simpson_vector(lambda y: tuple(killed_density(spec, y) * y ** p for p in (0, 1, 2)),
                                                 spec.m - 10 * spec.s, spec.b)
            self.assertAlmostEqual(mass, known["survival"], places=10)
            self.assertAlmostEqual(first + spec.reset * known["hit"], known["mean"], places=10)
            self.assertAlmostEqual(second + spec.reset ** 2 * known["hit"], known["second_moment"], places=10)
            self.assertAlmostEqual(known["hit"] + known["survival"], 1., places=14)
            self.assertGreater(known["variance"], 0.)
            # Nonlinear continuation cannot replace a sampled state by its mean.
            self.assertGreater(known["second_moment"], known["mean"] ** 2)

    def test_closed_first_derivatives_match_central_differences(self):
        for spec in (Kernel(), Kernel(mu=-.4, reset=.15)):
            known = terms(spec)
            for name in PARAMETERS:
                h = 1e-6
                plus = terms(replace(spec, **{name: getattr(spec, name) + h}))
                minus = terms(replace(spec, **{name: getattr(spec, name) - h}))
                for value, gradient in (("hit", "hit_gradient"), ("image_mass", "image_gradient"), ("mean", "mean_gradient")):
                    numerical = (plus[value] - minus[value]) / (2 * h)
                    self.assertAlmostEqual(known[gradient][name], numerical, delta=3e-8)

    def test_auxiliary_joint_score_matches_fixed_endpoint_derivative(self):
        spec = Kernel()
        for y, hit in ((.3, False), (.3, True), (1.5, True), (spec.b - .02, False)):
            score = joint_score(spec, y, hit)
            for name in PARAMETERS:
                h = 1e-7
                plus = replace(spec, **{name: getattr(spec, name) + h})
                minus = replace(spec, **{name: getattr(spec, name) - h})
                numerical = (joint_log_density(plus, y, hit) - joint_log_density(minus, y, hit)) / (2 * h)
                self.assertAlmostEqual(score[name], numerical, delta=8e-7)

    def test_logarithmic_barrier_score_divergence_has_analytic_lower_bound(self):
        spec = Kernel(); upper = .01
        coefficient = barrier_second_moment_lower_bound(spec, 1e-8, upper)["unit_residual_asymptotic_coefficient"]
        for eta in (1e-4, 1e-6, 1e-8):
            y = spec.b - eta; score = joint_score(spec, y, False)
            scaled = eta * killed_density(spec, y) * score["b"] ** 2
            self.assertAlmostEqual(scaled, coefficient, delta=coefficient * 15 * eta + 1e-7)
            for name in ("x", "mu", "sigma", "dt"):
                self.assertLess(abs(eta * score[name]), 20 * eta)
        integrals = []
        for lower in (1e-4, 1e-6, 1e-8):
            value, = simpson_vector(lambda u: (math.exp(u) * killed_density(spec, spec.b - math.exp(u))
                                  * joint_score(spec, spec.b - math.exp(u), False)["b"] ** 2,),
                                  math.log(lower), math.log(upper), panels=1024)
            bound = barrier_second_moment_lower_bound(spec, lower, upper)
            self.assertGreater(value, bound["lower_bound"])
            self.assertGreater(bound["coefficient"], 0.)
            integrals.append(value)
        self.assertGreater(integrals[2], integrals[1])
        self.assertAlmostEqual((integrals[2] - integrals[1]) / math.log(100), coefficient, delta=2e-6)

    def test_gaussian_pathwise_with_conditional_hit_lr_moves_the_singularity(self):
        spec = Kernel(); eta = 1e-7
        z = (spec.b - eta - spec.m) / spec.s
        score = reparameterized_hit_score(spec, z, False)
        expected = {"b": 1., "x": -1., "mu": -spec.dt,
                    "sigma": -(spec.b - spec.m) / spec.sigma}
        for name, limit in expected.items():
            self.assertAlmostEqual(eta * score[name], limit, delta=2e-6)
        # The full fixed-y joint score does not have this x/mu/sigma singularity.
        for name in ("x", "mu", "sigma"):
            self.assertLess(abs(eta * joint_score(spec, spec.b - eta, False)[name]), 2e-6)

    def test_lipschitz_boundary_residual_removes_the_local_infinite_second_moment(self):
        spec = Kernel(); upper = .01; a = 2 * spec.d / spec.s ** 2
        gmax = 1 / (spec.s * math.sqrt(2 * math.pi))
        # With residual y-b, density*score^2*residual^2 <= C*eta near the boundary.
        analytic_upper = gmax * (a + 2 * upper / spec.s ** 2) ** 2 / a * upper ** 2 / 2
        values = []
        for lower in (1e-4, 1e-8):
            value, = simpson_vector(lambda u: (math.exp(3 * u) * killed_density(spec, spec.b - math.exp(u))
                                  * joint_score(spec, spec.b - math.exp(u), False)["b"] ** 2,),
                                  math.log(lower), math.log(upper), panels=1024)
            self.assertLess(value, analytic_upper)
            values.append(value)
        self.assertLess(values[1] - values[0], gmax * (a + 2 * upper / spec.s ** 2) ** 2 / a * 1e-8 / 2)

    def test_conditional_hit_marginal_gradient_matches_exact_first_moment(self):
        spec = Kernel(); known = terms(spec); event_bonus = .3
        reward = lambda hit, voltage: voltage + event_bonus * int(hit)
        derivative = lambda hit, voltage: 1.
        def integrand(z):
            value, gradient = conditional_bridge_gradient(spec, z, reward, derivative)
            return tuple(phi(z) * v for v in (value,) + tuple(gradient[name] for name in PARAMETERS))
        edge = (spec.b - spec.m) / spec.s
        left = simpson_vector(integrand, -10, edge, panels=4096)
        right = simpson_vector(integrand, edge, 10, panels=4096)
        values = tuple(a + b for a, b in zip(left, right))
        self.assertAlmostEqual(values[0], known["mean"] + event_bonus * known["hit"], places=10)
        for name, actual in zip(PARAMETERS, values[1:]):
            expected = known["mean_gradient"][name] + event_bonus * known["hit_gradient"][name]
            # The integrand derivative has a finite jump at the barrier; assign
            # the left endpoint value separately below to avoid a Simpson atom.
            left_limit = conditional_bridge_gradient(spec, math.nextafter(edge, -math.inf), reward, derivative)[1][name]
            at_edge = conditional_bridge_gradient(spec, edge, reward, derivative)[1][name]
            correction = (edge + 10) / 4096 / 3 * phi(edge) * (left_limit - at_edge)
            self.assertAlmostEqual(actual + correction, expected, delta=3e-9)

    def test_conditional_quantiles_and_implicit_gradients(self):
        spec = Kernel(); known = terms(spec)
        for u in (.001, .1, .5, .9, .999):
            quantile = survival_quantile(spec, u)
            y = quantile["endpoint"]
            self.assertLess(y, spec.b)
            self.assertLess(abs(quantile["conditional_cdf_residual"]), 1e-12)
            self.assertFalse(quantile["roundoff_certified"])
            for name in PARAMETERS:
                h = 2e-5
                plus = survival_quantile(replace(spec, **{name: getattr(spec, name) + h}), u)["endpoint"]
                minus = survival_quantile(replace(spec, **{name: getattr(spec, name) - h}), u)["endpoint"]
                self.assertAlmostEqual(quantile["gradient"][name], (plus - minus) / (2 * h), delta=8e-6)
        y = spec.b - 1e-4
        u = killed_cdf_gradient(spec, y)[0] / known["survival"]
        near = survival_quantile(spec, u)
        self.assertAlmostEqual(near["gradient"]["b"], 1., delta=.001)
        for name in ("x", "mu", "sigma", "dt"):
            self.assertAlmostEqual(near["gradient"][name], 0., delta=.001)

    def test_global_hit_split_and_finite_fixed_interior_bernoulli_information(self):
        spec = Kernel(); known = terms(spec)
        hit = split_hit_sample(spec, known["hit"] / 2, .5)
        survivor = split_hit_sample(spec, (1 + known["hit"]) / 2, .5)
        self.assertTrue(hit["hit"]); self.assertEqual(hit["voltage"], spec.reset)
        self.assertFalse(survivor["hit"]); self.assertLess(survivor["voltage"], spec.b)
        for name in PARAMETERS:
            mean = known["hit"] * hit["hit_score"][name] + known["survival"] * survivor["hit_score"][name]
            second = known["hit"] * hit["hit_score"][name] ** 2 + known["survival"] * survivor["hit_score"][name] ** 2
            self.assertAlmostEqual(mean, 0., places=14)
            self.assertAlmostEqual(second, known["hit_gradient"][name] ** 2 / (known["hit"] * known["survival"]), places=12)
        baseline, event_bonus = .4, .3
        def survivor_integrand(y):
            cdf, gradient = killed_cdf_gradient(spec, y)
            density = killed_density(spec, y)
            return tuple(-(y - baseline) * density * known["hit_gradient"][name] / known["survival"]
                         - cdf / known["survival"] * known["hit_gradient"][name] - gradient[name]
                         for name in PARAMETERS)
        survivor_gradient = simpson_vector(survivor_integrand, spec.m - 10 * spec.s, spec.b)
        for name, contribution in zip(PARAMETERS, survivor_gradient):
            actual = (contribution + (spec.reset + event_bonus - baseline) * known["hit_gradient"][name]
                      + known["hit"] * float(name == "reset"))
            self.assertAlmostEqual(actual, known["mean_gradient"][name] + event_bonus * known["hit_gradient"][name], delta=3e-10)
        # Y was sampled before bridge H but is NOT independent of global H.
        invalid_baseline_expectation = (2 * spec.d * known["image_mass"] * known["hit_gradient"]["b"]
                                        / (known["hit"] * known["survival"]))
        self.assertLess(invalid_baseline_expectation, -1e-4)

    def test_bridge_forward_can_use_implicit_conditional_backward_without_inversion(self):
        spec = Kernel()
        for z in (-2., -.5, .2, .8):
            endpoint = spec.m + spec.s * z
            probability = bridge_probability(spec, endpoint)
            draw = bridge_sample(spec, z, (1 + probability) / 2)
            self.assertFalse(draw["hit"])
            transport = survival_transport_gradient(spec, draw["voltage"])
            inverse = survival_quantile(spec, transport["conditional_uniform"])
            self.assertAlmostEqual(inverse["endpoint"], draw["voltage"], places=12)
            for name in PARAMETERS:
                self.assertAlmostEqual(inverse["gradient"][name], transport["gradient"][name], delta=1e-10)

    def test_sampling_contract_and_interior_boundary_rejections(self):
        spec = Kernel(); z = .1; p = bridge_probability(spec, spec.m + spec.s * z)
        self.assertTrue(bridge_sample(spec, z, p / 2)["hit"])
        self.assertFalse(bridge_sample(spec, z, (1 + p) / 2)["hit"])
        self.assertTrue(bridge_sample(spec, 5., .999)["hit"])
        with self.assertRaises(ValueError):
            Kernel(x=1.1)
        with self.assertRaises(ValueError):
            Kernel(dt=0.)
        with self.assertRaises(ValueError):
            Kernel(sigma=0.)
        with self.assertRaises(ValueError):
            joint_score(spec, spec.b, False)
        with self.assertRaises(ValueError):
            survival_quantile(spec, 0.)


if __name__ == "__main__":
    unittest.main()
