"""Qualify the actual force, rate Jacobian, stepper clock and stored candidates."""
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import time
import unittest
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from operators import PhysicalNetwork, reference
from compiler import BirthDeathRiskCompiler, RiskProgrammingError, killed_generator

CLOCKS = ("continuous_generator", "implicit_euler")
RECORDS = {}


def make_compiler(clock):
    return BirthDeathRiskCompiler(PhysicalNetwork('hcsn', dtype=np.float64),
                                 PhysicalNetwork('hcsn', dtype=np.float32),
                                 diffusion=reference.DIFFUSION, top=reference.TOP,
                                 reference=reference.REFERENCE, clock=clock)


class ActualBirthDeathCompilerTests(unittest.TestCase):
    def test_rate_and_risk_jacobians(self):
        rows = []
        for clock in CLOCKS:
            compiler = make_compiler(clock)
            for u in (-25., -10., 0., 10., 25.):
                up, down, dup, ddown = compiler.rates_and_derivatives(u)
                epsilon = 1e-4
                up_plus, down_plus, _, _ = compiler.rates_and_derivatives(u + epsilon)
                up_minus, down_minus, _, _ = compiler.rates_and_derivatives(u - epsilon)
                np.testing.assert_allclose(dup, (up_plus - up_minus) / (2 * epsilon), rtol=2e-6, atol=2e-8)
                np.testing.assert_allclose(ddown, (down_plus - down_minus) / (2 * epsilon), rtol=2e-6, atol=2e-8)
                self.assertTrue(np.all(dup[:-1] < 0) and np.all(ddown > 0))
                q, absorption = killed_generator(up, down)
                np.testing.assert_allclose(q.sum(axis=0), -absorption, atol=1e-12, rtol=1e-12)
                for discount in (.2, .8):
                    result = compiler.evaluate(u, discount)
                    difference = (compiler.evaluate(u + epsilon, discount)['risk']
                                  - compiler.evaluate(u - epsilon, discount)['risk']) / (2 * epsilon)
                    error = abs(difference - result['derivative'])
                    self.assertLessEqual(error, 2e-9 + 1e-5 * abs(result['derivative']))
                    self.assertGreater(result['derivative'], 0)
                    rows.append({**result, 'central_difference': difference, 'derivative_error': error,
                                 'rate_up_derivative_max_error': float(np.max(abs(dup - (up_plus-up_minus)/(2*epsilon)))),
                                 'rate_down_derivative_max_error': float(np.max(abs(ddown - (down_plus-down_minus)/(2*epsilon))))})
        RECORDS['jacobians'] = rows

    def test_scalar_roundtrips_and_reference_bias(self):
        proposals = []
        for clock in CLOCKS:
            compiler = make_compiler(clock)
            before = compiler._identity()
            for u in (-20., -5., 5., 20.):
                for discount in (.2, .8):
                    target = compiler.evaluate(u, discount)['risk']
                    proposal = compiler.compile_single(discount, target, context_without_bias=.75)
                    self.assertAlmostEqual(proposal['proposed_control'], u, delta=2e-8)
                    self.assertLessEqual(proposal['stored_residual'], 2e-6)
                    raw = proposal['proposed_bias_for_reference_context'] + .75
                    self.assertAlmostEqual(30 * np.tanh(raw / 30), u, delta=2e-8)
                    proposals.append(proposal)
            self.assertEqual(compiler._identity(), before)
        RECORDS['scalar_proposals'] = proposals

    def test_shared_control_pair_and_incompatible_targets(self):
        rows = []
        for clock in CLOCKS:
            compiler = make_compiler(clock)
            q1, q2 = (compiler.evaluate(5., rate)['risk'] for rate in (.2, .8))
            compatible = compiler.compile_pair(.2, q1, .8, q2, context_without_bias=1.)
            first, incompatible_second = compiler.evaluate(0., .2)['risk'], compiler.evaluate(.1, .8)['risk']
            q2_bounds = [compiler.evaluate(u, .8)['risk'] for u in (-30., 30.)]
            self.assertTrue(q2_bounds[0] <= incompatible_second <= q2_bounds[1])
            with self.assertRaises(RiskProgrammingError):
                compiler.compile_pair(.2, first, .8, incompatible_second)
            rows.append({'compatible': compatible, 'incompatible_first_target': first,
                         'incompatible_second_target': incompatible_second,
                         'second_component_reachable_range': q2_bounds,
                         'laplace_necessary_inequality_satisfied': first**4 <= incompatible_second <= first,
                         'actual_second_at_first_control': compiler.evaluate(0., .8)['risk'],
                         'incompatible_pair_rejected': True})
        RECORDS['pairs'] = rows

    def test_reachability_endpoints_and_post_storage_rejection(self):
        rows = []
        for clock in CLOCKS:
            compiler = make_compiler(clock)
            endpoint = compiler.evaluate(30., .2)['risk']
            unreachable = endpoint + (1 - endpoint) / 2
            with self.assertRaises(RiskProgrammingError):
                compiler.compile_single(.2, unreachable)
            proposal = compiler.compile_single(.2, endpoint)
            self.assertIsNone(proposal['proposed_raw_drive'])
            with self.assertRaises(RiskProgrammingError):
                compiler.compile_single(.2, endpoint, context_without_bias=0.)
            target = compiler.evaluate(.123456789, .2)['risk']
            accepted = compiler.compile_single(.2, target)
            with self.assertRaises(RiskProgrammingError):
                compiler.compile_single(.2, target, fp32_tolerance=1e-13)
            with self.assertRaises(RiskProgrammingError):
                compiler.compile_single(.2, target, context_without_bias=1e308)
            rows.append({'clock': clock, 'unreachable_target': unreachable,
                         'endpoint_risk': endpoint, 'unreachable_rejected': True,
                         'strict_fp32_rejected': True, 'ordinary_budget_proposal': accepted})
        RECORDS['rejections'] = rows

    def test_implicit_euler_geometric_series_and_original_step(self):
        compiler = make_compiler('implicit_euler')
        rows = []
        for u in (-10., 5., 20.):
            up, down, _, _ = compiler.rates_and_derivatives(u)
            q, absorption = killed_generator(up, down)
            dt, n = compiler.model64.dt, len(up)
            transition = np.linalg.solve(np.eye(n) - dt * q, np.eye(n))
            event_kernel = dt * transition.T @ absorption
            basis = np.zeros((n, 1, compiler.model64.state_size))
            basis[:, 0, :n] = np.eye(n)
            next_state, event = compiler.model64.step(basis, np.full((n, 1), u))
            kernel_error = float(np.max(abs(next_state[:, 0, :n].T - transition)))
            event_error = float(np.max(abs(event[:, 0] - event_kernel)))
            self.assertLess(kernel_error, 1e-12)
            self.assertLess(event_error, 1e-12)
            for discount in (.2, .8):
                z = np.exp(-discount * dt)
                h = np.linalg.solve(np.eye(n) - z * transition.T, z * event_kernel)
                geometric = float(compiler.model64.geo['reset'] @ h)
                result = compiler.evaluate(u, discount)
                error = abs(geometric - result['risk'])
                self.assertLess(error, 2e-11)
                rows.append({'control': u, 'discount': discount, 'geometric_risk': geometric,
                             'resolvent_risk': result['risk'], 'risk_error': error,
                             'original_step_kernel_error': kernel_error, 'original_step_event_error': event_error})
        RECORDS['clock_qualification'] = rows

    def test_actual_fp32_killed_first_hit_trajectory(self):
        compiler = make_compiler('implicit_euler')
        model = compiler.model32
        n = len(model.geo['reset'])
        state = np.zeros((1, 1, model.state_size), dtype=np.float32)
        state[..., :n] = model.geo['reset']
        controls = np.array([[5.]], dtype=np.float32)
        discounts = np.array([.2, .8])
        factors, discounted_time, accumulated = np.exp(-discounts * model.dt), np.ones(2), np.zeros(2)
        tail_bound = np.inf
        for step in range(1, 10001):
            state, event = model.step(state, controls)
            discounted_time *= factors
            accumulated += discounted_time * float(event.item())
            state[..., n:] = 0.
            surviving = float(state[..., :n].astype(np.float64).sum())
            tail_bound = float(np.max(discounted_time * surviving))
            if tail_bound < 1e-8:
                break
        self.assertLess(tail_bound, 1e-8)
        rows = []
        for index, rate in enumerate(discounts):
            expected = compiler.evaluate(5., float(rate), stored_coefficients=True)
            error = abs(float(accumulated[index]) - expected['risk'])
            self.assertLessEqual(error, 3e-6 + tail_bound)
            rows.append({'discount': float(rate), 'event_stream_risk': float(accumulated[index]),
                         'stored_coefficient_resolvent_risk': expected['risk'], 'absolute_error': error})
        RECORDS['fp32_original_step_trajectory'] = {'steps': step, 'tail_bound': tail_bound,
                                                    'refractory_zeroed_to_test_first_hit': True, 'rows': rows}

    def test_stale_geometry_refuses_reuse(self):
        compiler = make_compiler('continuous_generator')
        compiler.model64.geo['force'][0] += 1e-4
        with self.assertRaises(RiskProgrammingError):
            compiler.evaluate(0., .2)
        RECORDS['stale_geometry_rejected'] = True

    def test_wrong_physical_constants_refused(self):
        correct = dict(diffusion=reference.DIFFUSION, top=reference.TOP, reference=reference.REFERENCE)
        for field in correct:
            wrong = dict(correct)
            wrong[field] = 1.01 * wrong[field] + .001
            with self.assertRaises(RiskProgrammingError):
                BirthDeathRiskCompiler(PhysicalNetwork('hcsn', dtype=np.float64),
                                       PhysicalNetwork('hcsn', dtype=np.float32),
                                       clock='continuous_generator', **wrong)
        RECORDS['mismatched_physical_constants_rejected'] = True


if __name__ == '__main__':
    began = time.perf_counter()
    buffer = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ActualBirthDeathCompilerTests)
    result = unittest.TextTestRunner(stream=buffer, verbosity=2).run(suite)
    report = {'passed': result.wasSuccessful(), 'tests': result.testsRun, 'failures': len(result.failures),
              'errors': len(result.errors), 'seconds': time.perf_counter() - began,
              'python': platform.python_version(), 'numpy': np.__version__,
              'fresh_task_data_or_labels_read': False, 'source_model_edited': False,
              'source_sha256': {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in (HERE/'compiler.py', HERE/'test_compiler.py', HERE/'PROTOCOL.md', HERE.parent/'operators.py')},
              'records': RECORDS}
    (HERE/'test_output.txt').write_text(buffer.getvalue())
    (HERE/'qualification.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(buffer.getvalue())
    print(json.dumps({key: report[key] for key in ('passed', 'tests', 'failures', 'errors', 'seconds')}))
    raise SystemExit(not result.wasSuccessful())
