"""Independent numerical/analytic regression checks for the local control prototype."""
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import time
import unittest
import numpy as np
import scipy
from scipy.linalg import expm
from scipy.integrate import solve_ivp
from shared_control_contraction import (
    solve_local_frames, solve_local_moments, diagnose_local_moments,
    OutsideProvedRegion, EndpointNotReachable, NumericalRangeError,
    NumericalConvergenceError, DELTA_LIMIT_SQUARED,
)
from shared_moment_reachability import moments_from_rows, empty_moments

METRICS = {"analytic_cases": 0, "generic_shooting_cases": 0,
           "ode_cases": 0, "shard_merge_orders": 0,
           "max_gamma_error": 0.0, "max_full_flow_error": 0.0,
           "max_ode_error": 0.0, "max_energy_relative_error": 0.0,
           "max_iterations": 0, "solutions": []}
RNG = np.random.default_rng(2026121701)


def norm(x):
    return float(np.linalg.norm(x))


def record(solution, expected_gamma=None):
    METRICS["max_iterations"] = max(METRICS["max_iterations"], solution.iterations)
    if expected_gamma is not None:
        METRICS["max_gamma_error"] = max(
            METRICS["max_gamma_error"], norm(solution.gamma - expected_gamma))
    METRICS["solutions"].append(solution.as_dict())


class LocalControlChecks(unittest.TestCase):
    def assert_near(self, actual, expected, tolerance):
        self.assertLessEqual(norm(np.asarray(actual) - np.asarray(expected)),
                             tolerance)

    def test_scalar_logarithms_and_tiny_displacement(self):
        for delta in (0., 1e-18, -1e-18, 1e-12, -1e-12, 1e-6, -.01,
                      .01, 7/320, -7/320):
            result = solve_local_frames([[1.]], [[delta]], duration=2.)
            gamma = math.log1p(delta)
            self.assert_near(result.gamma, [[gamma]],
                             5e-12 * abs(gamma) + 1e-32)
            self.assert_near(result.flow_increment(1), [[delta]],
                             5e-12 * abs(delta) + 1e-32)
            if gamma:
                expected_energy = gamma * gamma / 4
                relative = abs(result.energy / expected_energy - 1)
                self.assertLess(relative, 1e-11)
                METRICS["max_energy_relative_error"] = max(
                    METRICS["max_energy_relative_error"], relative)
            else:
                self.assertEqual(result.energy, 0.)
            record(result, np.array([[gamma]]))
            METRICS["analytic_cases"] += 1

    def test_rank_one_analytic_scale_and_rotation(self):
        for d in (2, 7, 64):
            basis, _ = np.linalg.qr(RNG.normal(size=(d, 2)))
            u, v = basis[:, :1], basis[:, 1:2]
            for a, theta in ((0., .02), (.01, 0.), (.01, .01),
                             (-.01, .01), (1e-12, 1e-12)):
                along = math.expm1(a) - 2 * math.exp(a) * math.sin(theta/2)**2
                displacement = along*u + math.exp(a)*math.sin(theta)*v
                result = solve_local_frames(u, displacement, duration=3.)
                expected = a*u + theta*v
                self.assert_near(result.gamma, expected, 8e-13)
                self.assertLessEqual(result.compressed_dimension, 2)
                self.assert_near(result.energy, (a*a+theta*theta)/6,
                                 1e-14 * max(1e-20, (a*a+theta*theta)/6))
                record(result, expected)
                METRICS["analytic_cases"] += 1

    def test_spd_subspace_unique_optimum(self):
        d, r = 12, 3
        u, _ = np.linalg.qr(RNG.normal(size=(d, r)))
        z, _ = np.linalg.qr(RNG.normal(size=(r, r)))
        eigenvalues = np.array([.008, -.006, .004])
        b = (z * eigenvalues) @ z.T
        increment = (z * np.expm1(eigenvalues)) @ z.T
        result = solve_local_frames(u, u @ increment, duration=.4)
        self.assert_near(result.n, u @ b @ u.T, 6e-13)
        self.assert_near(result.energy, float(eigenvalues @ eigenvalues) / .8,
                         8e-16)
        self.assert_near(result.control(.31), u @ b @ u.T / .4, 2e-12)
        record(result, u @ b)
        METRICS["analytic_cases"] += 1

    def test_generic_known_small_roots_and_independent_exponential(self):
        for d, r in ((2, 1), (3, 2), (6, 2), (12, 3), (16, 8)):
            u, _ = np.linalg.qr(RNG.normal(size=(d, r)))
            gamma = RNG.normal(size=(d, r))
            gamma *= .015 / norm(gamma)
            n = gamma @ u.T
            reference = expm(n-n.T) @ expm(n.T)
            displacement = (reference - np.eye(d)) @ u
            result = solve_local_frames(u, displacement, duration=1.7)
            gamma_error = norm(result.gamma - gamma)
            self.assertLess(gamma_error, 3e-13)
            for s in (0., .13, .5, 1.):
                exact_formula = expm(s*(n-n.T)) @ expm(s*n.T)
                err = norm(result.flow(s) - exact_formula)
                self.assertLess(err, 4e-13)
                METRICS["max_full_flow_error"] = max(
                    METRICS["max_full_flow_error"], err)
            record(result, gamma)
            METRICS["generic_shooting_cases"] += 1

    def test_external_ode_full_flow_and_energy(self):
        d, r, duration = 5, 2, .7
        u, _ = np.linalg.qr(RNG.normal(size=(d, r)))
        gamma = RNG.normal(size=(d, r))
        gamma *= .019 / norm(gamma)
        n = gamma @ u.T
        endpoint = expm(n-n.T) @ expm(n.T)
        result = solve_local_frames(u, (endpoint-np.eye(d)) @ u,
                                    duration=duration)
        # Integrate the defining ODE independently with SciPy exponentials,
        # using the known original Gamma, not the implementation's flow.
        def rhs(s, flat):
            q = expm(s*(n-n.T))
            a_normalized = q @ n @ q.T
            return (a_normalized @ flat.reshape(d, d)).ravel()
        integration = solve_ivp(rhs, (0, 1), np.eye(d).ravel(), method="DOP853",
                                rtol=3e-13, atol=3e-14,
                                t_eval=np.linspace(0., 1., 17))
        self.assertTrue(integration.success)
        for j, s in enumerate(integration.t):
            error = norm(result.flow(float(s))
                         - integration.y[:, j].reshape(d, d))
            self.assertLess(error, 5e-13)
            METRICS["max_ode_error"] = max(METRICS["max_ode_error"], error)
        nodes, weights = np.polynomial.legendre.leggauss(12)
        integrated_energy = 0.
        for x, weight in zip(nodes, weights):
            s = (x+1)/2
            q = expm(s*(n-n.T))
            a = q @ n @ q.T / duration
            integrated_energy += duration * weight * np.sum(a*a) / 4
        relative = abs(result.energy / integrated_energy - 1)
        self.assertLess(relative, 1e-11)
        METRICS["max_energy_relative_error"] = max(
            METRICS["max_energy_relative_error"], relative)
        METRICS["ode_cases"] += 1
        METRICS["ode_rhs_evaluations"] = integration.nfev
        record(result, gamma)

    def test_exact_gate_boundary_and_outside(self):
        for sign in (-1, 1):
            edge = Fraction(sign*7, 320)
            values = (edge, edge*(1-Fraction(1, 10**30)),
                      edge*(1+Fraction(1, 10**30)))
            for idx, delta in enumerate(values):
                moments = moments_from_rows([[1]], [[1+delta]],
                                            coordinate_contract="boundary-v1")
                gate = diagnose_local_moments(moments)
                if idx < 2:
                    self.assertEqual(gate.status, "admitted")
                    self.assertLessEqual(gate.displacement_squared,
                                         DELTA_LIMIT_SQUARED)
                    result = solve_local_moments(moments)
                    self.assertLess(norm(result.gamma)
                                    - abs(math.log1p(float(delta))), 2e-12)
                else:
                    self.assertEqual(gate.status, "outside_proved_region")
                    with self.assertRaises(OutsideProvedRegion):
                        solve_local_moments(moments)

    def test_shard_merge_exact_gate_and_same_shared_field(self):
        import itertools
        x = [[1,0,0], [0,1,0], [1,1,0], [2,-1,0]]
        q = Fraction
        f = [[1+q(1,1000), q(2,1000), 0],
             [-q(1,1000), 1-q(1,1000), 0],
             [q(3,1000), q(2,1000), 1]]
        y = [[sum(f[i][j]*row[j] for j in range(3)) for i in range(3)]
             for row in x]
        shards = [moments_from_rows([a], [b], coordinate_contract="same-v1")
                  for a, b in zip(x, y)]
        direct = moments_from_rows(x, y, coordinate_contract="same-v1")
        expected_gate = diagnose_local_moments(direct)
        expected = solve_local_moments(direct)
        for ordering in itertools.permutations(shards):
            merged = empty_moments(3, coordinate_contract="same-v1")
            for shard in ordering:
                merged = merged.merge(shard)
            self.assertEqual(merged, direct)
            self.assertEqual(diagnose_local_moments(merged), expected_gate)
            result = solve_local_moments(merged)
            self.assert_near(result.n, expected.n, 0.)
            METRICS["shard_merge_orders"] += 1
        self.assert_near(expected.apply(np.array(x, dtype=float).T),
                         np.array(y, dtype=float).T, 2e-13)

    def test_exact_tiny_rational_increment_survives(self):
        delta = Fraction(1, 10**18)
        moments = moments_from_rows([[1]], [[1+delta]],
                                    coordinate_contract="tiny-v1")
        result = solve_local_moments(moments)
        self.assertGreater(result.gamma[0,0], 0)
        self.assertAlmostEqual(result.gamma[0,0] / float(delta), 1, places=12)
        # An unrepresentable rational update is a numerical range error.
        too_small = moments_from_rows([[1]], [[1+Fraction(1, 10**400)]],
                                       coordinate_contract="tiny-v1")
        self.assertEqual(diagnose_local_moments(too_small).status, "admitted")
        with self.assertRaises(NumericalRangeError):
            solve_local_moments(too_small)

    def test_unreachable_and_outside_are_distinct(self):
        collapse = moments_from_rows([[1,0]], [[0,0]],
                                      coordinate_contract="different-status-v1")
        self.assertEqual(diagnose_local_moments(collapse).status, "not_reachable")
        with self.assertRaises(EndpointNotReachable):
            solve_local_moments(collapse)
        far = moments_from_rows([[1,0]], [[-1,0]],
                                 coordinate_contract="different-status-v1")
        self.assertEqual(diagnose_local_moments(far).status,
                         "outside_proved_region")
        with self.assertRaises(OutsideProvedRegion):
            solve_local_moments(far)
        reverse_full = moments_from_rows([[1,0],[0,1]], [[-1,0],[0,1]],
                                          coordinate_contract="different-status-v1")
        self.assertEqual(diagnose_local_moments(reverse_full).status,
                         "not_reachable")

    def test_zero_data_and_zero_increment(self):
        result = solve_local_moments(empty_moments(4, coordinate_contract="empty-v1"))
        self.assertEqual(result.rank, 0)
        self.assertEqual(result.energy, 0)
        self.assert_near(result.flow(.5), np.eye(4), 0)
        self.assert_near(result.control(.5), np.zeros((4,4)), 0)
        fixed = solve_local_frames(np.eye(3), np.zeros((3,3)))
        self.assertEqual(fixed.iterations, 0)
        self.assertEqual(fixed.energy, 0)

    def test_time_range_and_energy_scaling(self):
        for duration in (1e-300, 1e300):
            result = solve_local_frames([[1.]], [[.01]], duration=duration)
            target = math.log1p(.01)**2 / (2*duration)
            self.assertLess(abs(result.energy/target-1), 1e-11)
        with self.assertRaises(NumericalRangeError):
            solve_local_frames([[1.]], [[.01]], duration=5e-324)
        with self.assertRaises(NumericalRangeError):
            solve_local_frames([[1.]], [[1e-160]], duration=1e300)
        with self.assertRaises(NumericalRangeError):
            solve_local_frames([[1.]], [[.01]], duration=Fraction(1, 10**400))

    def test_numerical_failure_not_silent_success(self):
        with self.assertRaises(NumericalRangeError):
            solve_local_frames([[2.]], [[.01]])
        with self.assertRaises(NumericalConvergenceError):
            solve_local_frames([[1.]], [[.02]], max_iterations=1)
        with self.assertRaises(ValueError):
            solve_local_frames([[1.+1.j]], [[0.]])
        x = [[1,0], [1,Fraction(1,10**12)]]
        moments = moments_from_rows(x, x, coordinate_contract="condition-v1")
        self.assertEqual(diagnose_local_moments(moments).status, "admitted")
        with self.assertRaises(NumericalRangeError):
            solve_local_moments(moments)


def main():
    root = Path(__file__).resolve().parent
    names = ["shared_moment_reachability.py", "shared_control_contraction.py",
             "test_shared_control_contraction.py"]
    before = {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
              for name in names}
    started = time.perf_counter()
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(LocalControlChecks)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    after = {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
             for name in names}
    receipt = {
        "schema": "hepta.shared-local-control.actual-numerical-checks.v1",
        "python": platform.python_version(), "numpy": np.__version__,
        "scipy": scipy.__version__, "tests_run": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors),
        "skips": len(result.skipped), "successful": result.wasSuccessful(),
        "wall_seconds": time.perf_counter()-started,
        "source_sha256_before": before, "source_sha256_after": after,
        "sources_unchanged": before == after,
        "metrics": METRICS, "test_log": stream.getvalue(),
        "scope": "Actual local NumPy/SciPy reference calculation, not native HIA or a model experiment",
        "interval_rounding_proof": False,
    }
    print(json.dumps(receipt, indent=2, allow_nan=False))
    return 0 if result.wasSuccessful() and before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())

