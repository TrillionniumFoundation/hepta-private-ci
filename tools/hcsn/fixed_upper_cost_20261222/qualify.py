"""Independent high-precision, boundary-value and finite-difference checks."""
import argparse
from dataclasses import replace
import json
import math
from pathlib import Path
import platform
import sys
import time
import unittest
import mpmath as mp
import numpy as np
from scipy.integrate import quad, solve_bvp
from fixed_upper import FixedUpperModel

METRICS = {}


def record(name, value):
    METRICS[name] = max(METRICS.get(name, 0.0), float(abs(value)))


def oracle(model, boundary, x, *, raw=False):
    """Original unscaled two-exponential formulas at 80 decimal digits."""
    with mp.workdps(80):
        mu, d, r, q, tau, upper, reset = map(mp.mpf, vars(model).values())
        b, x = mp.mpf(boundary), mp.mpf(x)
        length, y = upper-b, max(x-b, mp.mpf(0))
        p = (-mu+mp.sqrt(mu*mu+4*d*r))/(2*d)
        n = (-mu-mp.sqrt(mu*mu+4*d*r))/(2*d)
        a = (1-mp.exp(n*length))/(mp.exp(p*length)-mp.exp(n*length))
        c = q/r*(y-a*mp.expm1(p*y)/p-(1-a)*mp.expm1(n*y)/n)
        slope = q/r*(1-a*mp.exp(p*y)-(1-a)*mp.exp(n*y))
        curvature = -q/r*(a*p+(1-a)*n)
        intervention = (q*b+d*curvature)/r
        z = mp.exp((n-p)*length)
        hit = (p*mp.exp(n*y)-n*z*mp.exp(p*y))/(p-n*z)
        result = [c, slope, intervention+c, hit]
        return result if raw else np.array(list(map(float, result)))


class FixedUpperQualification(unittest.TestCase):
    def test_scaled_fields_against_independent_high_precision_formula(self):
        base = FixedUpperModel()
        models = [base, replace(base, mu=0), replace(base, mu=0.7),
                  replace(base, mu=-5), replace(base, mu=5),
                  replace(base, discount=0.003, delay=0.0001)]
        for model in models:
            for gap in [1e-10, 0.02, 0.5, 20.0, 1000.0]:
                boundary = model.reset-gap
                field = model.fields(boundary)
                for x in [boundary, model.reset, boundary+0.37*field.length, model.upper]:
                    expected = oracle(model, boundary, x)
                    actual = np.array([field.call(x), field.call_slope(x),
                                       field.value(x), field.hitting(x)])
                    error = np.max(np.abs(actual-expected)/(1+np.abs(expected)))
                    record('high_precision_scaled_error', error)
                    self.assertLess(error, 2e-10)

    def test_independent_differential_equation_solver(self):
        base = FixedUpperModel()
        for model in [base, replace(base, mu=0), replace(base, mu=0.2)]:
            b = -0.4
            field = model.fields(b)
            grid = np.linspace(0, field.length, 200)
            d, r, q, mu = model.diffusion, model.discount, model.reward, model.mu
            solve = solve_bvp(lambda y, z: np.array([z[1], (r*z[0]-mu*z[1]-q)/d]),
                              lambda left, right: np.array([left[0], right[0]]),
                              grid, np.zeros((2, len(grid))), tol=1e-9, max_nodes=20000)
            self.assertTrue(solve.success, solve.message)
            for fraction in [0.05, 0.3, 0.7, 1.0]:
                y = fraction*field.length
                c = quad(lambda t: solve.sol(t)[0], 0, y, epsabs=2e-10)[0]
                record('independent_bvp_call_error', c-field.call(b+y))
                self.assertAlmostEqual(c, field.call(b+y), delta=2e-7)
            record('independent_bvp_curvature_error', solve.sol(0)[1]-field.curvature)
            self.assertAlmostEqual(solve.sol(0)[1], field.curvature, delta=2e-7)

    def test_shape_cost_and_inverse_derivatives(self):
        base = FixedUpperModel()
        for model in [base, replace(base, mu=0), replace(base, mu=0.7)]:
            for b in [-1.0, -0.4, 0.1]:
                f = model.fields(b)
                step = 2e-5
                plus, minus = model.fields(b+step), model.fields(b-step)
                slope_fd = (plus.cost-minus.cost)/(2*step)
                error = abs(slope_fd-f.cost_slope)/(1+abs(f.cost_slope))
                record('cost_slope_fd_error', error)
                self.assertLess(error, 3e-8)
                x = model.reset
                shape_fd = (plus.value(x)-minus.value(x))/(2*step)
                expected = f.shape_derivative*f.hitting(x)
                record('value_shape_fd_error', (shape_fd-expected)/(1+abs(expected)))
                self.assertAlmostEqual(shape_fd, expected, delta=3e-7)
                h = 1e-5*(f.cost-model.minimum_cost)
                bp, bm = model.solve_cost(f.cost+h).boundary, model.solve_cost(f.cost-h).boundary
                inverse_fd = (bp-bm)/(2*h)
                record('inverse_fd_relative_error', inverse_fd*f.cost_slope-1)
                self.assertAlmostEqual(inverse_fd*f.cost_slope, 1, delta=3e-7)
                vp, vm = model.fields(bp).value(x), model.fields(bm).value(x)
                value_fd = (vp-vm)/(2*h)
                expected = f.value_cost_derivative(x)
                record('value_cost_fd_error', (value_fd-expected)/(1+abs(expected)))
                self.assertAlmostEqual(value_fd, expected, delta=5e-7)

    def test_near_reset_global_inverse_and_asymptote(self):
        model = FixedUpperModel()
        for gap in [1e-12, 1e-9, 1e-5, 0.1, 10.0, 1e6]:
            cost = model.minimum_cost+model.cost_excess_from_gap(gap)
            solution = model.solve_cost(cost)
            # Input cost itself has finite precision near a nonzero Kmin.
            bound = 2e-14*max(1.0, gap)
            record('inverse_gap_scaled_error', (solution.reset_gap-gap)/max(1.0, gap))
            self.assertAlmostEqual(solution.reset_gap, gap, delta=bound)
            self.assertLess(solution.db_dcost, 0)
        p, n = model.roots
        q, r, d, x = model.reward, model.discount, model.diffusion, model.reset
        uncontrolled = q*x/r+q*model.mu/(r*r)-q/(r*p)*math.exp(p*(x-model.upper))
        for cost in [100.0, 1e4, 1e8]:
            solution = model.solve_cost(cost)
            asymptote = -r/q*cost+d*n/r+r*model.survival/q*uncontrolled
            record('large_cost_asymptote_scaled_error', (solution.boundary-asymptote)/(1+cost))
            self.assertAlmostEqual(solution.boundary, asymptote, delta=1e-8*(1+cost))
            self.assertAlmostEqual(solution.db_dcost, -r/q, delta=1e-10)
            self.assertAlmostEqual(model.fields(solution.boundary).value(x), uncontrolled, delta=1e-10)

    def test_endpoint_slopes_matching_and_risk(self):
        model = FixedUpperModel()
        for b in [-2.0, -0.4, 0.1]:
            f = model.fields(b)
            self.assertEqual(f.call(b), 0)
            self.assertEqual(f.call_slope(b), 0)
            self.assertEqual(f.call_slope(model.upper), 0)
            self.assertEqual(f.hitting_slope(model.upper), 0)
            self.assertAlmostEqual(f.intervention, -f.cost+model.survival*f.value(model.reset), places=12)
            self.assertAlmostEqual(f.risk(b), model.missing+model.survival*f.risk(model.reset), places=13)
            self.assertGreater(f.curvature, 0)
            self.assertLess(f.cost_slope, 0)
            self.assertLess(f.hitting_slope(b), 0)

    def test_normalized_features_differentiate_changing_length(self):
        model = replace(FixedUpperModel(), mu=0.3)
        for b in [-1.0, -0.4, 0.1]:
            f = model.fields(b)
            step = 1e-6*(f.cost-model.minimum_cost)
            plus = model.fields(model.solve_cost(f.cost+step).boundary)
            minus = model.fields(model.solve_cost(f.cost-step).boundary)
            for x in [b-0.1, b, model.reset, model.upper]:
                for name in ['normalized_call', 'risk']:
                    actual = getattr(f, name+'_cost_derivative')(x)
                    expected = (getattr(plus, name)(x)-getattr(minus, name)(x))/(2*step)
                    error = abs(actual-expected)/(1+abs(actual))
                    record(name+'_cost_fd_error', error)
                    self.assertLess(error, 3e-6)
                    if x != b:
                        record(name+'_cost_fd_error_away_from_contact', error)
                    else:
                        hp = model.fields(model.solve_cost(f.cost+step/2).boundary)
                        hm = model.fields(model.solve_cost(f.cost-step/2).boundary)
                        refined = (getattr(hp, name)(x)-getattr(hm, name)(x))/step
                        self.assertLess(abs(actual-refined)/(1+abs(actual)), 0.6*error+1e-9)

    def test_positive_minimum_and_invalid_domains(self):
        model = replace(FixedUpperModel(), upper=-0.2, reset=-1.0)
        self.assertGreater(model.minimum_cost, 0)
        for cost in [0, model.minimum_cost, math.inf, math.nan]:
            with self.assertRaises(ValueError):
                model.solve_cost(cost)
        self.assertLess(model.solve_cost(model.minimum_cost+0.01).boundary, model.reset)
        for model_args in [{'diffusion':0}, {'delay':0}, {'discount':-1}, {'reset':2}]:
            with self.assertRaises(ValueError):
                FixedUpperModel(**model_args)
        with self.assertRaises(ValueError):
            model.fields(model.reset)

    def test_cancellation_and_representability_regressions(self):
        cases = [(FixedUpperModel(mu=5, discount=1e-16, reset=0, upper=1), 1e-20),
                 (FixedUpperModel(mu=5, discount=1e-16, reset=0, upper=1), 1e-22),
                 (FixedUpperModel(mu=0, reset=0, upper=1e-14), 1e-16)]
        for model, gap in cases:
            with mp.workdps(120):
                reset, g = mp.mpf(model.reset), mp.mpf(gap)
                initial = oracle(model, reset, reset, raw=True)[2]
                c, _, v, _ = oracle(model, reset-g, reset, raw=True)
                delta = mp.exp(-mp.mpf(model.discount)*mp.mpf(model.delay))
                expected = float((1-delta)*(initial-v+c)+delta*c)
            actual = model.cost_excess_from_gap(gap)
            record('extreme_cancellation_relative_error', actual/expected-1)
            self.assertAlmostEqual(actual/expected, 1, delta=2e-13)
        model = cases[0][0]
        field = model.fields(-0.2)
        actual = np.array([field.call(0), field.call_slope(0), field.value(0), field.hitting(0)])
        expected = oracle(model, -0.2, 0)
        error = np.max(np.abs(actual-expected)/(1+np.abs(expected)))
        record('small_discount_full_field_scaled_error', error)
        self.assertLess(error, 2e-14)
        model = FixedUpperModel(reset=1e16, upper=1e16+2)
        with self.assertRaisesRegex(ArithmeticError, 'physical boundary'):
            model.solve_cost(model.minimum_cost+1)
        model = FixedUpperModel()
        solution = model.solve_cost(1e20)
        self.assertEqual(solution.reset_gap, model.reset-solution.boundary)
        f, p = model.fields(solution.boundary), model.roots[0]
        exponential = math.exp(p*(model.reset-model.upper))
        limit = model.reward*model.reset/model.discount+model.reward*model.mu/model.discount**2-model.reward/(model.discount*p)*exponential
        record('huge_cost_value_absolute_error', f.value(model.reset)-limit)
        self.assertAlmostEqual(f.value(model.reset), limit, delta=1e-13)
        self.assertAlmostEqual(f.call_slope(model.reset), model.reward/model.discount*(1-exponential), delta=1e-13)
        for name in ['call_curvature', 'hitting_slope']:
            with self.assertRaises(ValueError):
                getattr(f, name)(-math.inf)
        model = FixedUpperModel(mu=1e200, reset=-1, upper=0)
        f = model.fields(-2)
        expected = -6.25e-202  # Independently checked original formula at 800 and 1000 digits.
        record('resolved_nonzero_value_relative_error', f.value(0)/expected-1)
        self.assertAlmostEqual(f.value(0)/expected, 1, delta=2e-15)
        self.assertLess(f.intervention, 0)
        self.assertGreater(model.minimum_cost, 0)
        self.assertTrue(math.isfinite(f.normalized_call_cost_derivative(model.reset)))
        self.assertEqual(f.risk_cost_derivative(model.reset), 0)
        model = cases[2][0]
        f = model.fields(-1e-16)
        self.assertEqual(f.call_curvature(f.boundary), f.curvature)
        self.assertAlmostEqual(f.call_curvature(model.upper)/f.curvature, -1, delta=2e-15)
        symmetric = model.fields(-model.upper)
        self.assertEqual(symmetric.call_curvature(0), 0)

    def test_ordinary_cost_against_independent_high_precision_equation(self):
        model, cost = FixedUpperModel(), 0.01
        solution = model.solve_cost(cost)
        with mp.workdps(80):
            delta = mp.exp(-mp.mpf(model.discount)*mp.mpf(model.delay))
            def equation(boundary):
                initial = oracle(model, boundary, boundary, raw=True)[2]
                reset = oracle(model, boundary, model.reset, raw=True)[2]
                return delta*reset-initial-mp.mpf(cost)
            expected = mp.findroot(equation, (mp.mpf('0.04'), mp.mpf('0.05')))
            residual = float(abs(equation(mp.mpf(solution.boundary))))
            boundary_error = abs(solution.boundary-float(expected))
        record('ordinary_cost_boundary_high_precision_error', boundary_error)
        record('ordinary_cost_equation_high_precision_residual', residual)
        self.assertLess(boundary_error, 2e-15)
        self.assertLess(residual, 1e-15)
        self.assertEqual(solution.reset_gap, model.reset-solution.boundary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(FixedUpperQualification))
    receipt = {'model':'fixed_physical_upper_wall_cost_inverse', 'tests':result.testsRun,
               'failures':len(result.failures), 'errors':len(result.errors),
               'passed':result.wasSuccessful(), 'elapsed_seconds':time.perf_counter()-started,
               'python':platform.python_version(), 'platform':platform.platform(),
               'metrics':METRICS, 'scope':'stationary scalar fields and sensitivities; no network training'}
    if args.output:
        args.output.write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps(receipt, indent=2))
    sys.exit(0 if result.wasSuccessful() else 1)
