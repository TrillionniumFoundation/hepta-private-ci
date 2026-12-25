"""Actual independent analytic and integer checks for rational control bounds."""
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import io
import itertools
import json
from pathlib import Path
import platform
import time
import unittest
import mpmath as mp
import numpy as np
from shared_control_contraction import solve_local_moments
from shared_moment_reachability import moments_from_rows, empty_moments
from shared_control_rational_bound import (
    sqrt_upper, rationalize_binary64_matrix, bound_stored_control,
    ExactControlPreconditionError, OutsideRationalVerifierProfile,
)

REPORTS = []
COUNTS = {"sqrt_enclosures": 0, "scalar_analytic_checks": 0,
          "rank_one_checks": 0, "merge_orders": 0}
mp.mp.dps = 110


def mp_fraction(x):
    x = Fraction(x)
    return mp.mpf(x.numerator)/x.denominator


def record(value):
    result = value.as_dict()
    REPORTS.append(result)
    return result


class RationalBoundChecks(unittest.TestCase):
    def test_integer_square_root_upper(self):
        values = [Fraction(n, d) for n in range(50) for d in range(1,32)]
        values += [Fraction(1, 10**1200), Fraction(10**1200, 3),
                   Fraction((1<<200)**2-1, 1), Fraction((1<<200)**2+1, 1),
                   Fraction(49, 102400), Fraction(0)]
        for q in values:
            upper = sqrt_upper(q, 192)
            self.assertGreaterEqual(upper*upper, q)
            lower = max(Fraction(0), upper-Fraction(1,1<<192))
            if q:
                self.assertLess(lower*lower, q)
            else:
                self.assertEqual(upper, 0)
            COUNTS["sqrt_enclosures"] += 1

    def test_scalar_parameter_field_flow_energy_bounds(self):
        for delta in (Fraction(1,100), -Fraction(1,100), Fraction(7,320)):
            moments = moments_from_rows([[1]], [[1+delta]],
                                        coordinate_contract="rational-scalar-v1")
            numerical = solve_local_moments(moments, duration=.7)
            raw = rationalize_binary64_matrix(numerical.n.tolist())
            report = record(bound_stored_control(moments, raw,
                                                 duration=Fraction(7,10)))
            self.assertTrue(report["valid_error_bound"])
            self.assertTrue(report["raw_accuracy_accepted"])
            exact_n = mp.log1p(mp_fraction(delta))
            raw_n = mp_fraction(raw[0][0])
            param_bound = mp_fraction(report["raw_parameter_error_upper"])
            self.assertLessEqual(abs(raw_n-exact_n), param_bound)
            for s in (mp.mpf(0), mp.mpf(".1"), mp.mpf(".5"), mp.mpf(1)):
                flow_error = abs(mp.exp(s*raw_n)-mp.exp(s*exact_n))
                self.assertLessEqual(flow_error,
                                     mp_fraction(report["raw_flow_uniform_error_upper"]))
            control_error = abs(raw_n-exact_n)/mp.mpf(".7")
            self.assertLessEqual(control_error,
                                 mp_fraction(report["raw_field_uniform_error_upper"]))
            true_energy = exact_n**2/mp.mpf("1.4")
            error = abs(mp_fraction(report["raw_energy_exact"])-true_energy)
            self.assertLessEqual(error,
                                 mp_fraction(report["raw_energy_absolute_error_upper"]))
            endpoint = abs(mp.exp(raw_n)-(1+mp_fraction(delta)))
            self.assertLessEqual(endpoint,
                mp_fraction(report["projected_original_rows_endpoint_frobenius_error_upper"]))
            COUNTS["scalar_analytic_checks"] += 1

    def test_rank_one_known_solution_and_raw_projection_distance(self):
        q = Fraction
        x = [[1,0,0],[2,0,0],[-1,0,0]]
        v = [1,q(1,100),q(1,200)]
        y = [[a[0]*b for b in v] for a in x]
        moments = moments_from_rows(x,y,coordinate_contract="rank-one-v1")
        numerical = solve_local_moments(moments)
        raw = [list(row) for row in rationalize_binary64_matrix(numerical.n.tolist())]
        raw[1][2] += q(1,10**8)
        bound = bound_stored_control(moments, raw)
        report = record(bound)
        self.assertTrue(report["projected_accuracy_accepted"])
        self.assertFalse(report["raw_accuracy_accepted"])
        self.assertEqual(Fraction(report["projection_distance_squared"]), q(1,10**16))
        length = mp.sqrt(mp.mpf(1)/8000)
        angle = mp.atan(length)
        truth = [mp.log1p(mp.mpf(1)/8000)/2,
                 angle*mp.mpf(".01")/length, angle*mp.mpf(".005")/length]
        raw_error = mp.sqrt(sum(
            (mp_fraction(raw[i][j])-(truth[i] if j==0 else 0))**2
            for i in range(3) for j in range(3)))
        projected_error = mp.sqrt(sum(
            (mp_fraction(bound.projected_initial_matrix[i][j])
             -(truth[i] if j==0 else 0))**2
            for i in range(3) for j in range(3)))
        self.assertLessEqual(raw_error, mp_fraction(report["raw_parameter_error_upper"]))
        self.assertLessEqual(projected_error,
                             mp_fraction(report["projected_parameter_error_upper"]))
        COUNTS["rank_one_checks"] += 1

    def test_valid_large_bound_is_not_requested_accuracy(self):
        moments = moments_from_rows([[1]], [[Fraction(101,100)]],
                                    coordinate_contract="poor-candidate-v1")
        report = record(bound_stored_control(moments, [[0]]))
        self.assertTrue(report["valid_error_bound"])
        self.assertFalse(report["raw_accuracy_accepted"])
        self.assertEqual(report["exponential_product_operator_tail_upper"], "0")
        self.assertGreater(Fraction(report["raw_parameter_error_upper"]), Fraction(1,100))
        good = solve_local_moments(moments)
        report = record(bound_stored_control(
            moments,rationalize_binary64_matrix(good.n.tolist()),
            requested_parameter_error=Fraction(1,10**30)))
        self.assertFalse(report["raw_accuracy_accepted"])

    def test_identity_zero_rank_and_nonzero_candidate(self):
        empty = empty_moments(3, coordinate_contract="empty-v1")
        report = record(bound_stored_control(empty, np.zeros((3,3),dtype=int).tolist()))
        self.assertEqual(Fraction(report["raw_parameter_error_upper"]), 0)
        self.assertTrue(report["raw_accuracy_accepted"])
        fixed = moments_from_rows([[1]], [[1]], coordinate_contract="identity-v1")
        report = record(bound_stored_control(fixed, [[Fraction(1,100)]]))
        upper = Fraction(report["raw_parameter_error_upper"])
        self.assertGreaterEqual(upper, Fraction(1,100))
        self.assertLess(upper-Fraction(1,100), Fraction(1,1<<160))
        self.assertIsNone(report["exact_p8_residual_squared"])
        self.assertIsNone(report["exponential_product_operator_tail_upper"])
        self.assertFalse(report["raw_accuracy_accepted"])

    def test_invalid_inputs_and_profile_rejected(self):
        moments = moments_from_rows([[1]], [[Fraction(101,100)]],
                                    coordinate_contract="invalid-v1")
        with self.assertRaises(ValueError):
            bound_stored_control(moments, [[.01]])
        with self.assertRaises(ExactControlPreconditionError):
            bound_stored_control(moments, [[1]])
        far = moments_from_rows([[1]], [[Fraction(103,100)]],
                                coordinate_contract="far-v1")
        with self.assertRaises(ExactControlPreconditionError):
            bound_stored_control(far, [[0]])
        collapse = moments_from_rows([[1]], [[0]],
                                     coordinate_contract="collapse-v1")
        with self.assertRaises(ExactControlPreconditionError):
            bound_stored_control(collapse, [[0]])
        too_wide = empty_moments(9, coordinate_contract="dimension-v1")
        with self.assertRaises(OutsideRationalVerifierProfile):
            bound_stored_control(too_wide, [[0]*9 for _ in range(9)])
        with self.assertRaises(ValueError):
            rationalize_binary64_matrix([[float("inf")]])
        with self.assertRaises(ValueError):
            sqrt_upper(Fraction(-1))

    def test_exact_merged_bound_identical(self):
        q=Fraction
        xs=[[1,0],[2,0],[-1,0]]
        ys=[[a[0],a[0]*q(1,100)] for a in xs]
        shards=[moments_from_rows([x],[y],coordinate_contract="merge-v1")
                for x,y in zip(xs,ys)]
        whole=moments_from_rows(xs,ys,coordinate_contract="merge-v1")
        raw=rationalize_binary64_matrix(solve_local_moments(whole).n.tolist())
        expected=bound_stored_control(whole,raw).as_dict()
        for order in itertools.permutations(shards):
            merged=empty_moments(2,coordinate_contract="merge-v1")
            for shard in order:merged=merged.merge(shard)
            self.assertEqual(bound_stored_control(merged,raw).as_dict(),expected)
            COUNTS["merge_orders"] += 1
        record(bound_stored_control(whole,raw))

    def test_tiny_stored_increment_and_extreme_rational_duration(self):
        delta=Fraction(1,10**200)
        moments=moments_from_rows([[1]],[[1+delta]],coordinate_contract="tiny-v1")
        numerical=solve_local_moments(moments,duration=1e-300)
        raw=rationalize_binary64_matrix(numerical.n.tolist())
        bound=bound_stored_control(moments,raw,duration=Fraction(1,10**300))
        report=record(bound)
        self.assertTrue(report["valid_error_bound"])
        self.assertTrue(report["raw_accuracy_accepted"])
        self.assertGreater(Fraction(report["raw_energy_exact"]),0)
        json.dumps(report,allow_nan=False)


def main():
    here=Path(__file__).resolve().parent
    files=["shared_moment_reachability.py","shared_control_contraction.py",
           "shared_control_rational_bound.py","test_shared_control_rational_bound.py"]
    digest=lambda:{name:hashlib.sha256((here/name).read_bytes()).hexdigest() for name in files}
    before=digest()
    stream=io.StringIO()
    start=time.perf_counter()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(RationalBoundChecks))
    receipt={"schema":"hepta.shared-control.rational-bound.actual-checks.v1",
      "python":platform.python_version(),"mpmath":mp.__version__,
      "tests_run":result.testsRun,"failures":len(result.failures),
      "errors":len(result.errors),"skipped":len(result.skipped),
      "successful":result.wasSuccessful(),"wall_seconds":time.perf_counter()-start,
      "source_sha256_before":before,"source_sha256_after":digest(),
      "sources_unchanged":before==digest(),"test_log":stream.getvalue(),
      "counts":COUNTS,"bound_reports":REPORTS,
      "exact_arithmetic_scope":"All verifier bounds use Fraction and integer upward sqrt. mpmath is an independent numerical oracle only.",
      "model_or_hia_execution":False}
    print(json.dumps(receipt,indent=2,allow_nan=False))
    return 0 if result.wasSuccessful() and before==digest() else 1

if __name__=="__main__":
    raise SystemExit(main())

