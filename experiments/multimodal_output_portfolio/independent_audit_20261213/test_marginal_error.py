"""Independent finite checks of a conditional, not empirically certified, bound."""
from itertools import permutations
import unittest

import numpy as np
from scipy.optimize import linprog


def tv(left, right):
    return float(0.5 * np.abs(np.asarray(left) - np.asarray(right)).sum())


def maximal_kernel(source, target):
    """A maximal coupling disintegrated as a source-to-target Markov kernel."""
    source, target = np.asarray(source), np.asarray(target)
    overlap = np.minimum(source, target)
    surplus, deficit = source - overlap, target - overlap
    joint = np.diag(overlap)
    mass = float(surplus.sum())
    if mass > 0:
        joint += np.outer(surplus, deficit) / mass
    return np.divide(joint, source[:, None],
                     out=np.broadcast_to(target, joint.shape).copy(),
                     where=source[:, None] > 0)


def glue_registered_marginals(joint, registered_one, registered_two):
    """Preserve dependence as far as this explicit coordinate coupling permits."""
    p, a, b = (np.asarray(x, dtype=float)
               for x in (joint, registered_one, registered_two))
    if p.shape != (a.size, b.size) or a.ndim != 1 or b.ndim != 1:
        raise ValueError("common product-space dimensions required")
    for value in (p, a, b):
        if (not np.isfinite(value).all() or np.any(value < 0)
                or not np.isclose(value.sum(), 1, rtol=0, atol=1e-12)):
            raise ValueError("normalized finite probability distributions required")
    left = maximal_kernel(p.sum(1), a)
    right = maximal_kernel(p.sum(0), b)
    return left.T @ p @ right


def minimum_tv_lp(p, a, b):
    """Independent L1 projection LP, not the maximal-coupling construction."""
    n, m = p.shape
    size = n * m
    equality = np.zeros((n + m, 2 * size))
    for i in range(n):
        equality[i, i * m:(i + 1) * m] = 1
    for j in range(m):
        equality[n + j, j:size:m] = 1
    identity = np.eye(size)
    result = linprog(
        np.r_[np.zeros(size), np.full(size, 0.5)],
        A_ub=np.block([[identity, -identity], [-identity, -identity]]),
        b_ub=np.r_[p.ravel(), -p.ravel()], A_eq=equality, b_eq=np.r_[a, b],
        bounds=(0, None), method="highs",
    )
    if not result.success:
        raise ArithmeticError(result.message)
    return float(result.fun)


def run_checks():
    u, error, delta = 1 / 3, 0.1, 0.07
    p = np.array([[0, u-error, 2*error], [u-error, 0, 0],
                  [2*error, 0, u-2*error]])
    marginal = np.full(3, u)
    q = glue_registered_marginals(p, marginal, marginal)
    reward = np.zeros((3, 3))
    reward[1:, 1:] = 1
    nominal = min(float(reward[np.arange(3), order].mean())
                  for order in permutations(range(3)))
    eps1, eps2 = tv(p.sum(1), marginal), tv(p.sum(0), marginal)
    floor = nominal - delta - float(np.ptp(reward)) * min(1, eps1 + eps2)
    actual = float(np.sum(p * (reward - delta)))
    hidden_paths = np.array([[[1., 1.], [0., 0.]], [[0., 0.], [1., 1.]]])
    n = 10
    registered, true = np.ones((n, n)), 1 - np.eye(n)
    true_law = np.eye(n) / n
    return {
        "scope": "Finite analytic checks; no certified V10 marginal or payoff error",
        "real_v10_certificate": False,
        "tight_example": {"true_joint": p.tolist(), "registered_joint": q.tolist(),
                          "eps1": eps1, "eps2": eps2, "delta": delta, "range": 1.0,
                          "constructed_tv": tv(p, q),
                          "minimum_tv_lp": minimum_tv_lp(p, marginal, marginal),
                          "nominal_lower": nominal, "conditional_floor": floor,
                          "true_reward": actual, "tightness_error": abs(actual-floor)},
        "hidden_observation": {"clairvoyant_value": float(hidden_paths.max(0).mean()),
                               "constant_observation_policy_value": float(hidden_paths.mean((1, 2)).max())},
        "mean_error_not_uniform": {"product_mean_error": float(np.abs(registered-true).mean()),
                                   "uniform_error": float(np.abs(registered-true).max()),
                                   "true_value": float(np.sum(true_law*true)),
                                   "false_mean_error_floor": 1-float(np.abs(registered-true).mean())},
    }


class MarginalErrorTests(unittest.TestCase):
    def test_gluing_matches_registered_marginals_and_sum_bound(self):
        for seed in range(10):
            p = np.random.default_rng(seed).dirichlet(np.full(12, 0.3)).reshape(3, 4)
            a, b = np.full(3, 1 / 3), np.full(4, 1 / 4)
            q = glue_registered_marginals(p, a, b)
            np.testing.assert_allclose(q.sum(1), a, atol=1e-12)
            np.testing.assert_allclose(q.sum(0), b, atol=1e-12)
            self.assertLessEqual(tv(p, q), min(1, tv(p.sum(1), a)+tv(p.sum(0), b))+1e-12)
            self.assertLessEqual(minimum_tv_lp(p, a, b), tv(p, q)+1e-12)

    def test_sum_coefficient_and_payoff_error_are_simultaneously_tight(self):
        result = run_checks()["tight_example"]
        self.assertAlmostEqual(result["constructed_tv"], result["eps1"]+result["eps2"])
        self.assertAlmostEqual(result["minimum_tv_lp"], result["constructed_tv"])
        self.assertLess(result["tightness_error"], 1e-14)
        self.assertGreater(result["conditional_floor"], 0)

    def test_hidden_information_and_average_error_are_not_certificates(self):
        report = run_checks()
        hidden = report["hidden_observation"]
        self.assertAlmostEqual(hidden["clairvoyant_value"], 1)
        self.assertAlmostEqual(hidden["constant_observation_policy_value"], 0.5)
        average = report["mean_error_not_uniform"]
        self.assertAlmostEqual(average["true_value"], 0)
        self.assertGreater(average["false_mean_error_floor"], 0.8)
        self.assertFalse(report["real_v10_certificate"])


if __name__ == "__main__":
    unittest.main()
