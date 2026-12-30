"""Independent current-point and nonlinear checks for boundary summaries."""

from dataclasses import replace
from fractions import Fraction
import unittest
import numpy as np

from .bounded_quadratic import assess_step, merge, solve_step, summarize


def block(j, r, delta, owner="a", ids=None, lip=0., bits=0, mass=1.,
          contract="point/basis/objective"):
    ids = ids or [owner + str(i) for i in range(len(r))]
    return summarize(j, r, delta, lipschitz=lip, contract=contract, owner=owner,
                     observation_ids=ids, mass=mass, quantization_bits=bits)


class BoundedQuadraticTests(unittest.TestCase):
    def test_affine_rebase_prevents_wrong_direction(self):
        s = block([[1.]], [1.], [2.])
        step, result = solve_step(s, ridge=.25, radius=4.)
        self.assertAlmostEqual(s.rhs[0], -1.)
        self.assertAlmostEqual(step[0], -.8)
        self.assertLess(.5 * (1 + step[0])**2, .5)
        self.assertGreater(.5 * (1 + .8)**2, .5)
        self.assertTrue(result["positive_model_margin"])

    def test_disjoint_weighted_merge_equals_current_quadratic(self):
        j = np.array([[1., 2.], [-1., 1.], [3., 0.], [2., -.5]])
        r = np.array([1., -2., .5, 3.])
        delta = np.array([.25, -.125])
        parts = [block(j[:2], r[:2], delta, "a", mass=.4),
                 block(j[2:], r[2:], delta, "b", mass=.7)]
        s = merge(parts[::-1], expected_owners=["a", "b"])
        weights = np.diag([.4, .4, .7, .7])
        np.testing.assert_allclose(s.hessian, j.T @ weights @ j)
        np.testing.assert_allclose(s.rhs, j.T @ weights @ (r - j @ delta))
        step, result = solve_step(s, ridge=.1, radius=100.)
        np.testing.assert_allclose(step, np.linalg.solve(s.hessian + .1*np.eye(2), s.rhs))
        self.assertLess(result["parameter_error_bound"], 1e-12)

    def test_quantization_allowance_with_exact_rational_comparison(self):
        j = [[1.25, .375], [-.625, 1.75], [.125, -.25]]
        r = [.5, -.125, 1.75]
        exact = block(j, r, [0., 0.])
        for bits in (8, 16, 32):
            quant = block(j, r, [0., 0.], bits=bits)
            for field, allowance in (("hessian", "hessian_error"), ("rhs", "rhs_error")):
                error_squared = sum((Fraction(float(a)) - Fraction(float(b)))**2
                    for a, b in zip(getattr(exact, field).flat, getattr(quant, field).flat))
                self.assertLessEqual(error_squared, Fraction(getattr(quant, allowance))**2)
            self.assertLess(quant.payload_bytes, exact.payload_bytes)

    def test_nonlinear_staleness_quantization_and_posterior_bounds(self):
        rng = np.random.default_rng(239)
        for _ in range(24):
            a = rng.normal(size=(9, 3))
            q = .08 * rng.normal(size=(9, 3, 3))
            q = .5 * (q + q.transpose(0, 2, 1))
            value = lambda x: a @ x + .5 * np.einsum("i,kij,j->k", x, q, x)
            jac = lambda x: a + np.einsum("kij,j->ki", q, x)
            current, target = rng.normal(size=3)*.1, rng.normal(size=9)
            pieces = []
            for k in range(3):
                sl = slice(3*k, 3*k+3)
                source = current + rng.normal(size=3)*.02
                lip = np.sqrt(sum(np.linalg.norm(x, 2)**2 for x in q[sl]))
                pieces.append(block(jac(source)[sl], (target-value(source))[sl],
                                    current-source, str(k), lip=lip, bits=8))
            s = merge(pieces, expected_owners=["0", "1", "2"])
            jc, rc = jac(current), target-value(current)
            h, b = jc.T @ jc, jc.T @ rc
            self.assertLessEqual(np.linalg.norm(s.hessian-h, 2), s.hessian_error+1e-12)
            self.assertLessEqual(np.linalg.norm(s.rhs-b), s.rhs_error+1e-12)
            step, info = solve_step(s, ridge=.4, radius=.06)
            system = h + .4*np.eye(3)
            optimum = np.linalg.solve(system, b)
            error = step-optimum
            self.assertLessEqual(np.linalg.norm(error), info["parameter_error_bound"]+1e-11)
            self.assertLessEqual(.5*error @ system @ error,
                                 info["quadratic_suboptimality_bound"]+1e-11)
            after = target-value(current+step)
            actual = .5*(rc @ rc-after @ after)-.2*(step @ step)
            self.assertGreaterEqual(actual, info["descent_lower_bound"]-1e-11)

    def test_nonlinear_guard_can_conservatively_reject_improvement(self):
        s = block([[2.]], [-1.], [0.], lip=2.)
        self.assertTrue(assess_step(s, [-.05], ridge=.01)["positive_model_margin"])
        rejected = assess_step(s, [-.5], ridge=.01)
        self.assertFalse(rejected["positive_model_margin"])
        self.assertGreater(.5-.5*.5**4-.005*.5**2, 0.)

    def test_coverage_duplicates_and_contract_mismatch_rejected(self):
        a = block([[1.]], [1.], [0.], "a", ["row-a"])
        b = block([[1.]], [1.], [0.], "b", ["row-b"])
        for items, owners in (([a, a], ["a"]), ([a], ["a", "b"]),
                              ([a, replace(b, observations=a.observations)], ["a", "b"]),
                              ([a, replace(b, contract="different")], ["a", "b"])):
            with self.assertRaises(ValueError):
                merge(items, expected_owners=owners)

    def test_invalid_profiles_and_indefinite_solve_rejected(self):
        for kw in ({"lip": -1}, {"mass": 0}, {"bits": True},
                   {"bits": 7}, {"lip": float("nan")}):
            with self.assertRaises(ValueError):
                block([[1.]], [1.], [0.], **kw)
        with self.assertRaises(ValueError):
            block([[1.]], [float("inf")], [0.])
        s = block([[1.]], [1.], [0.])
        with self.assertRaises(ValueError):
            solve_step(s, ridge=0., radius=1.)
        with self.assertRaises(np.linalg.LinAlgError):
            solve_step(replace(s, hessian=np.array([[-2.]])), ridge=.1, radius=1.)


if __name__ == "__main__":
    unittest.main()
