"""Independent full-vocabulary and analytic checks for the scalar solver."""

import math
import unittest

import numpy as np

from ce_ray import (Ray, RayCell, RayObjective, interval_gap_bound,
                    interval_gap_with_derivative_uncertainty, minimize_ray)


def dense_full_vocabulary(hidden, logits, labels, protection, ray, alpha, beta, ridge):
    """Independent oracle: materialize all vocabulary columns and full gradients."""
    delta = ray.base + alpha * ray.direction
    current = logits.copy()
    current[:, ray.classes] += hidden @ delta
    peak = current.max(axis=1)
    mass = np.exp(current - peak[:, None])
    probs = mass / mass.sum(axis=1)[:, None]
    value = np.mean(np.log(mass.sum(axis=1)) + peak - current[np.arange(len(labels)), labels])
    target = np.eye(current.shape[1])[labels]
    gradient = hidden.T @ (probs - target)[:, ray.classes] / len(labels)
    if beta:
        pd = protection @ delta
        value += beta * np.sum(pd * pd) / (2 * len(protection))
        gradient += beta * protection.T @ pd / len(protection)
    value += ridge * np.sum(delta * delta) / 2
    gradient += ridge * delta
    derivative = float(np.sum(gradient * ray.direction))
    full_direction = np.zeros_like(current)
    full_direction[:, ray.classes] = hidden @ ray.direction
    mean = (probs * full_direction).sum(axis=1)
    covariance_product = probs * (full_direction - mean[:, None])
    hvp = hidden.T @ covariance_product[:, ray.classes] / len(labels)
    if beta:
        hvp += beta * protection.T @ (protection @ ray.direction) / len(protection)
    hvp += ridge * ray.direction
    return np.array([value, derivative, np.sum(hvp * ray.direction)])


class RayTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(20261219)
        self.h = rng.normal(size=(13, 4))
        self.z = rng.normal(size=(13, 9))
        self.y = np.array([0, 1, 4, 8, 2, 3, 7, 4, 5, 6, 8, 1, 2])
        self.p = rng.normal(size=(7, 4))
        self.ray = Ray(rng.normal(size=(4, 3)) * .2, [1, 4, 7],
                       base=rng.normal(size=(4, 3)) * .1)
        self.beta, self.ridge = 1.7, .13

    def objective(self, ray=None, beta=None, ridge=None):
        ray = self.ray if ray is None else ray
        beta = self.beta if beta is None else beta
        ridge = self.ridge if ridge is None else ridge
        cell = RayCell(ray, self.h, self.z, self.y, self.p)
        return RayObjective([cell], beta, ridge)

    def test_full_vocabulary_oracle_including_immutable_targets_and_affine_base(self):
        obj = self.objective()
        for alpha in [-.7, 0., .33, 1.2]:
            with self.subTest(alpha=alpha):
                got = obj.evaluate(alpha)
                expected = dense_full_vocabulary(self.h, self.z, self.y, self.p,
                                                 self.ray, alpha, self.beta, self.ridge)
                np.testing.assert_allclose([got.value, got.derivative, got.curvature],
                                           expected, rtol=3e-13, atol=3e-14)

    def test_unequal_shards_empty_owner_and_regularizer_once(self):
        ownership = [(slice(0, 1), slice(0, 3)), (slice(1, 6), slice(3, 3)),
                     (slice(6, 13), slice(3, 7)), (slice(0, 0), slice(0, 0))]
        cells = [RayCell(self.ray, self.h[t], self.z[t], self.y[t], self.p[p])
                 for t, p in ownership]
        split = RayObjective(cells, self.beta, self.ridge)
        whole = self.objective()
        self.assertEqual([cell.n for cell in cells], [1, 5, 7, 0])
        for alpha in [-.3, 0., .4, 1.]:
            left, right = split.evaluate(alpha), whole.evaluate(alpha)
            np.testing.assert_allclose([left.value, left.derivative, left.curvature],
                                       [right.value, right.derivative, right.curvature],
                                       rtol=3e-14, atol=3e-14)
        self.assertAlmostEqual(split.curvature_lower, whole.curvature_lower, places=13)
        self.assertAlmostEqual(split.curvature_upper, whole.curvature_upper, places=13)

    def test_existing_compressed_tail_cache_matches_full_logits(self):
        outside = np.ones(self.z.shape[1], dtype=bool)
        outside[self.ray.classes] = False
        tail = self.z[:, outside]
        peak = tail.max(axis=1)
        logmass = peak + np.log(np.exp(tail - peak[:, None]).sum(axis=1))
        compressed = RayCell.from_compressed(
            self.ray, self.h, self.z[:, self.ray.classes], logmass,
            self.z[np.arange(len(self.y)), self.y], self.y, self.p, self.z.shape[1])
        obj = RayObjective([compressed], self.beta, self.ridge)
        for alpha in [-.5, 0., .7]:
            a, b = obj.evaluate(alpha), self.objective().evaluate(alpha)
            np.testing.assert_allclose([a.value, a.derivative, a.curvature],
                                       [b.value, b.derivative, b.curvature], atol=2e-14)

    def test_global_curvature_bounds_over_the_complete_vocabulary(self):
        obj = self.objective()
        for alpha in np.linspace(-4., 4., 41):
            curvature = obj.evaluate(alpha).curvature
            self.assertGreaterEqual(curvature + 1e-13, obj.curvature_lower)
            self.assertLessEqual(curvature, obj.curvature_upper + 1e-13)

    def test_zero_base_protection_scalar_reuse_matches_full_objective(self):
        ray = Ray(self.ray.direction, self.ray.classes)
        obj = self.objective(ray=ray)
        for alpha in [-.5, 0., .2, 1.]:
            got = obj.evaluate(alpha)
            expected = dense_full_vocabulary(self.h, self.z, self.y, self.p,
                                             ray, alpha, self.beta, self.ridge)
            np.testing.assert_allclose([got.value, got.derivative, got.curvature],
                                       expected, rtol=3e-13, atol=3e-14)

    def test_all_classes_writable_and_single_class_zero_ce(self):
        ray = Ray([[2.]], [0], base=[[.3]])
        h = np.array([[1.], [3.]])
        z = np.array([[5.], [-7.]])
        labels = np.array([0, 0])
        cell = RayCell(ray, h, z, labels, np.empty((0, 1)))
        compressed = RayCell.from_compressed(ray, h, z, [-np.inf, -np.inf],
                                             z[:, 0], labels, np.empty((0, 1)), 1)
        for candidate in [cell, compressed]:
            obj = RayObjective([candidate], 0., .5)
            self.assertEqual(obj.curvature_lower, obj.curvature_upper)
            for alpha in [0., .2, 1.]:
                ev = obj.evaluate(alpha)
                self.assertAlmostEqual(ev.value, .25 * (.3 + 2 * alpha) ** 2)
                self.assertAlmostEqual(ev.curvature, 2.)

    @staticmethod
    def logistic_objective(direction=1., ridge=None):
        if ridge is None:
            ridge = 1 / (4 * math.log(3))
        ray = Ray([[direction]], [0])
        cell = RayCell(ray, [[1.]], [[0., 0.]], np.array([0]), np.empty((0, 1)))
        return RayObjective([cell], beta=0., ridge=ridge)

    def test_analytic_interior_optimum_and_finite_bisection(self):
        obj = self.logistic_objective()
        result = minimize_ray(obj, 0., 2., x_tolerance=0., gap_tolerance=1e-26)
        self.assertTrue(result.numerical_converged)
        self.assertAlmostEqual(result.alpha, math.log(3), places=11)
        self.assertLessEqual(result.evaluations, 100)
        self.assertLessEqual(result.gap_upper_diagnostic, 1e-26)

    def test_boundary_kkt_has_zero_gap_with_nonzero_gradient(self):
        low = minimize_ray(self.logistic_objective(direction=-1.), 0., 1.)
        self.assertEqual(low.termination, "lower_endpoint_kkt")
        self.assertEqual(low.alpha, 0.)
        self.assertGreater(low.derivative, 0.)
        self.assertEqual(low.gap_upper_diagnostic, 0.)
        high = minimize_ray(self.logistic_objective(ridge=.1), 0., .2)
        self.assertEqual(high.termination, "upper_endpoint_kkt")
        self.assertEqual(high.alpha, .2)
        self.assertLess(high.derivative, 0.)
        self.assertEqual(high.gap_upper_diagnostic, 0.)

    def test_zero_direction_is_constant_not_uniquely_identified(self):
        ray = Ray(np.zeros_like(self.ray.direction), self.ray.classes, base=self.ray.base)
        obj = self.objective(ray=ray)
        result = minimize_ray(obj, -.4, .8)
        self.assertEqual(result.termination, "constant_ray")
        self.assertEqual(result.alpha, 0.)
        self.assertEqual(result.gap_upper_diagnostic, 0.)
        self.assertEqual(obj.evaluate(-.4).value, obj.evaluate(.8).value)
        self.assertEqual(obj.evaluate(1e300).value, obj.evaluate(0.).value)

    def test_singleton_interval_and_exhaustion_status(self):
        obj = self.logistic_objective()
        singleton = minimize_ray(obj, .4, .4)
        self.assertEqual(singleton.termination, "singleton_interval")
        self.assertEqual(singleton.gap_upper_diagnostic, 0.)
        limited = minimize_ray(obj, 0., 2., x_tolerance=0., gap_tolerance=0., max_iterations=1)
        self.assertEqual(limited.termination, "iteration_limit")
        self.assertFalse(limited.numerical_converged)
        self.assertLessEqual(limited.bracket_lower, math.log(3))
        self.assertGreaterEqual(limited.bracket_upper, math.log(3))

    def test_gap_and_derivative_uncertainty_against_exact_quadratics(self):
        for optimum in [-2., .2, 3.]:
            lo, hi, curvature = 0., 1., 2.3
            constrained = np.clip(optimum, lo, hi)
            for alpha in [0., .25, .75, 1.]:
                deriv = curvature * (alpha - optimum)
                actual = .5 * curvature * ((alpha - optimum) ** 2 - (constrained - optimum) ** 2)
                got = interval_gap_bound(alpha, deriv, lo, hi, curvature)
                self.assertAlmostEqual(got, actual, places=13)
                robust = interval_gap_with_derivative_uncertainty(alpha, deriv - .1, deriv + .2,
                                                                 lo, hi, curvature)
                self.assertGreaterEqual(robust + 1e-13, actual)

    def test_large_common_parent_logit_shift_is_removed_before_projection(self):
        integers = np.rint(self.z)
        a = RayObjective([RayCell(self.ray, self.h, integers, self.y, self.p)], self.beta, self.ridge)
        b = RayObjective([RayCell(self.ray, self.h, integers + 2.**45, self.y, self.p)],
                         self.beta, self.ridge)
        for alpha in [-.5, .5]:
            x, y = a.evaluate(alpha), b.evaluate(alpha)
            np.testing.assert_array_equal([x.value, x.derivative, x.curvature],
                                          [y.value, y.derivative, y.curvature])

    def test_input_validation_does_not_change_the_problem(self):
        with self.assertRaises(ValueError):
            Ray(np.ones((2, 1), dtype=complex), [0])
        with self.assertRaises(ValueError):
            Ray([[1.]], [0, 0])
        with self.assertRaises(ValueError):
            RayCell(self.ray, self.h, self.z.astype(complex), self.y, self.p)
        with self.assertRaises(ValueError):
            RayObjective([RayCell(self.ray, self.h[:0], self.z[:0], self.y[:0], self.p)], 1., .1)
        with self.assertRaises(ValueError):
            RayObjective([RayCell(self.ray, self.h, self.z, self.y, self.p[:0])], 1., .1)
        other = Ray(self.ray.direction * 2., self.ray.classes, self.ray.base)
        with self.assertRaises(ValueError):
            RayObjective([RayCell(self.ray, self.h, self.z, self.y, self.p),
                          RayCell(other, self.h, self.z, self.y, self.p)], 1., .1)
        for lo, hi in [(1., 0.), (0., math.inf)]:
            with self.assertRaises(ValueError):
                minimize_ray(self.objective(), lo, hi)


if __name__ == "__main__":
    unittest.main()
