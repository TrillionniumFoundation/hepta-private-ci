"""Synthetic numerical/failure checks; no real-model or case03 input access."""
import math
import ast
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np
from scipy.special import softmax
import path_probability_floor as floor
import newton_cg_refinement as newton
from original_space_dual import original_space_dual


class NewtonCGChecks(unittest.TestCase):
    def test_internal_F64_probability_loss_is_a_bounded_numeric_rejection(self):
        problem = floor.prepare_problem(np.ones((1, 1)), np.zeros((1, 4)),
                                        np.array([0]), np.array([0, 1, 2]))
        start = np.array([[0., 1e18, 1e18]])
        value, report = newton.refine_inner(problem, start, 1., floor.grouped_loss_gradient, max_steps=1)
        np.testing.assert_array_equal(value, start)
        self.assertFalse(report['converged'])
        self.assertEqual(report['status'], 'numerical_refinement_rejection')
        self.assertIn('full-distribution qualification', report['error'])
        self.assertEqual(report['counts']['probability_evaluations'], 1)
        self.assertEqual(report['counts']['jacobi_builds'], 0)
        self.assertEqual(report['counts']['hvp_evaluations'], 0)

    def test_HVP_exception_retains_attempted_and_completed_PCG_progress(self):
        problem = floor.prepare_problem(np.ones((1, 1)), np.zeros((1, 2)), np.array([0]), np.array([0]))
        start = np.zeros((1, 1))
        with patch.object(newton, 'hessian_vector', side_effect=FloatingPointError('synthetic HVP failure')):
            value, report = newton.refine_inner(problem, start, 1., floor.grouped_loss_gradient)
        np.testing.assert_array_equal(value, start)
        self.assertFalse(report['converged'])
        self.assertEqual(report['status'], 'PCG_direction_rejected')
        self.assertEqual(report['counts']['hvp_evaluations'], 1)
        self.assertEqual(report['counts']['cg_iterations'], 1)
        cg = report['steps'][0]['pcg']
        self.assertEqual(cg['status'], 'PCG_numerical_rejection')
        self.assertEqual(cg['iterations'], 1)
        self.assertEqual(cg['completed_iterations'], 0)
        self.assertEqual(cg['phase'], 'CG_direction_HVP')

    def test_original_final_gates_and_preparation_are_unchanged(self):
        root = Path(__file__).resolve().parent
        old = ast.parse((root/'parent_v1/path_probability_floor.py').read_text())
        new = ast.parse((root/'path_probability_floor.py').read_text())
        old_functions = {node.name: node for node in old.body if isinstance(node, ast.FunctionDef)}
        new_functions = {node.name: node for node in new.body if isinstance(node, ast.FunctionDef)}
        for name in ('prepare_problem', 'grouped_loss_gradient', 'full_loss_gradient', '_svd_rank'):
            self.assertEqual(ast.dump(old_functions[name]), ast.dump(new_functions[name]), name)
        old_solver, new_solver = old_functions['solve_probability_floor'], new_functions['solve_probability_floor']
        old_defaults = dict(zip([arg.arg for arg in old_solver.args.kwonlyargs], old_solver.args.kw_defaults))
        new_defaults = dict(zip([arg.arg for arg in new_solver.args.kwonlyargs], new_solver.args.kw_defaults))
        for name, value in old_defaults.items():
            self.assertEqual(ast.dump(value), ast.dump(new_defaults[name]), name)
        def named_assignment(function, name):
            return [node.value for node in ast.walk(function) if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)]
        for name in ('accepted', 'roundoff_allowance'):
            self.assertEqual([ast.dump(value) for value in named_assignment(old_solver, name)],
                             [ast.dump(value) for value in named_assignment(new_solver, name)], name)
        for name in ('ready', 'diagnose'):
            previous = next(node for node in ast.walk(old_solver) if isinstance(node, ast.FunctionDef) and node.name == name)
            current = next(node for node in ast.walk(new_solver) if isinstance(node, ast.FunctionDef) and node.name == name)
            self.assertEqual(ast.dump(previous), ast.dump(current), name)

    def test_hvp_independent_dense_covariance_and_spectral_bounds(self):
        rng = np.random.default_rng(612206)
        a = rng.normal(size=(5, 3))
        # Two immutable categories ensure the writable subset has mass < 1.
        p = softmax(rng.normal(size=(5, 4)), axis=1)[:, :2]
        multiplier = 7.3
        dense = np.eye(6)
        for row, probability in zip(a, p):
            covariance = np.diag(probability)-np.outer(probability, probability)
            dense += multiplier*np.kron(np.outer(row, row), covariance)
        d = rng.normal(size=(3, 2))
        observed = newton.hessian_vector(a, p, multiplier, d)
        np.testing.assert_allclose(observed.ravel(), dense@d.ravel(), rtol=1e-13, atol=2e-14)
        np.testing.assert_allclose(newton.jacobi_diagonal(a, p, multiplier).ravel(), np.diag(dense), atol=1e-13)
        eigenvalues = np.linalg.eigvalsh(dense)
        self.assertGreaterEqual(eigenvalues.min(), 1.-1e-12)
        self.assertLessEqual(eigenvalues.max(), 1.+.5*multiplier*np.linalg.norm(a, 2)**2+1e-12)

    def test_hvp_matches_independent_full_vocabulary_gradient_difference(self):
        rng = np.random.default_rng(612207)
        h = rng.normal(size=(3, 4))
        z = rng.normal(size=(3, 7))
        y, writable = np.array([0, 2, 0]), np.array([0, 2])
        metric = np.diag([1., 2., 3., 4.])+.1*np.ones((4, 4))
        problem = floor.prepare_problem(h, z, y, writable, np.array([[0., 0., 0., 1.]]), metric)
        v = rng.normal(size=(problem.lift.shape[1], 2))*.2
        d = rng.normal(size=v.shape)
        multiplier = 2.7
        probabilities = newton.writable_probabilities(problem, v)
        current = z.copy()
        current[:, writable] += h@(problem.lift@v)
        np.testing.assert_allclose(probabilities, softmax(current, axis=1)[:, writable], atol=1e-15)
        def gradient(value):
            _, original, _ = floor.full_loss_gradient(problem, problem.lift@value)
            return value+multiplier*problem.lift.T@original
        step = 1e-6
        difference = (gradient(v+step*d)-gradient(v-step*d))/(2*step)
        np.testing.assert_allclose(newton.hessian_vector(problem.reduced_hidden, probabilities, multiplier, d),
                                   difference, rtol=2e-8, atol=1e-8)

    def test_tiny_target_probability_recomputed_without_cancellation(self):
        problem = floor.prepare_problem(np.ones((1, 1)), np.array([[-50., 0., 1.]]),
                                        np.array([0]), np.array([0]))
        v = np.zeros((1, 1))
        p = newton.writable_probabilities(problem, v)
        _, _, shifted, _ = floor.grouped_loss_gradient(problem, v)
        self.assertGreater(p[0, 0], 0.)
        self.assertEqual(float(shifted[0, 0]+1.), 0.)
        self.assertLess(float(p.sum()), 1e-20)
        np.testing.assert_allclose(p, softmax(np.array([[-50., 0., 1.]]), axis=1)[:, :1], rtol=1e-14)

    def test_stationarity_improves_when_F64_objective_does_not_change(self):
        problem = floor.prepare_problem(np.ones((1, 1)), np.array([[0., 1e20]]),
                                        np.array([0]), np.array([0]))
        start = np.array([[1.+1e-7]])
        value, report = newton.refine_inner(problem, start, 1., floor.grouped_loss_gradient)
        self.assertTrue(report['converged'], report)
        self.assertEqual(report['initial_objective'], report['final_objective'])
        self.assertGreater(report['initial_gradient_norm'], 9e-8)
        self.assertLess(report['final_gradient_norm'], 1e-14)
        np.testing.assert_array_equal(value, np.ones((1, 1)))
        self.assertEqual(report['counts']['newton_steps_accepted'], 1)

    def test_lambda_zero_identity_hessian_and_zero_step_budget(self):
        problem = floor.prepare_problem(np.eye(2), np.zeros((2, 3)), np.array([0, 1]), np.array([0, 1]))
        start = np.array([[.2, -.5], [.1, .9]])
        value, report = newton.refine_inner(problem, start, 0., floor.grouped_loss_gradient)
        self.assertTrue(report['converged'], report)
        np.testing.assert_allclose(value, 0., atol=1e-15)
        self.assertEqual(report['counts']['cg_iterations'], 1)
        unchanged, bounded = newton.refine_inner(problem, start, 0., floor.grouped_loss_gradient, max_steps=0)
        np.testing.assert_array_equal(unchanged, start)
        self.assertFalse(bounded['converged'])
        self.assertEqual(bounded['status'], 'bounded_newton_step_limit')
        self.assertEqual(bounded['counts']['grouped_loss_gradient_evaluations'], 1)

    def test_PCG_actual_residual_budget_and_nonpositive_curvature_rejection(self):
        g = np.ones((3, 2))
        weights = np.array([[1., 2.], [4., 7.], [10., 20.]])
        apply = lambda direction: weights*direction
        d, hd, rejected = newton.pcg_direction(g, np.ones_like(g), apply,
                                                relative_residual=1e-9, max_iterations=1)
        self.assertIsNone(d)
        self.assertIsNone(hd)
        self.assertEqual(rejected['iterations'], 1)
        self.assertGreater(rejected['actual_relative_residual'], 1e-9)
        d, hd, passed = newton.pcg_direction(g, np.ones_like(g), apply,
                                              relative_residual=1e-9, max_iterations=20)
        self.assertTrue(passed['accepted'], passed)
        np.testing.assert_allclose(d, -g/weights, atol=1e-10)
        self.assertLess(passed['merit_slope_over_gradient_norm_squared'], 0.)
        bad, _, record = newton.pcg_direction(g, np.ones_like(g), lambda x: -x,
                                               relative_residual=.25, max_iterations=20)
        self.assertIsNone(bad)
        self.assertEqual(record['status'], 'nonpositive_or_nonfinite_curvature')

    def test_PCG_recomputes_residual_after_recursive_zero(self):
        calls = []
        def inconsistent_hessian(direction):
            calls.append(direction.copy())
            # Fault injection: recursive first product appears exact, final one disagrees.
            return direction if len(calls) == 1 else 2*direction
        d, _, report = newton.pcg_direction(np.ones((1, 1)), np.ones((1, 1)), inconsistent_hessian,
                                             relative_residual=.25, max_iterations=8)
        self.assertIsNone(d)
        self.assertEqual(len(calls), 2)
        self.assertEqual(report['actual_relative_residual'], 1.)
        self.assertEqual(report['status'], 'actual_residual_or_merit_descent_rejected')

    def test_line_search_fault_never_replaces_last_admitted_point(self):
        problem = floor.prepare_problem(np.ones((1, 1)), np.zeros((1, 2)), np.array([0]), np.array([0]))
        start = np.zeros((1, 1))
        def faulty_gradient(_problem, value):
            # Deliberate inconsistent oracle: all trial merit values remain unchanged.
            return 0., 1.-value, np.ones((1, 1)), np.zeros(1)
        value, report = newton.refine_inner(problem, start, 1., faulty_gradient,
                                            max_steps=2, max_backtracks=3)
        np.testing.assert_array_equal(value, start)
        self.assertFalse(report['converged'])
        self.assertEqual(report['status'], 'bounded_residual_merit_line_search_rejected')
        self.assertEqual(report['counts']['backtracking_evaluations'], 3)
        self.assertEqual(report['counts']['grouped_loss_gradient_evaluations'], 4)
        self.assertEqual(report['counts']['newton_steps_accepted'], 0)

    def test_trial_numeric_failure_is_counted_and_preserves_current_point(self):
        problem = floor.prepare_problem(np.ones((1, 1)), np.zeros((1, 2)), np.array([0]), np.array([0]))
        start = np.zeros((1, 1))
        def fail_trial(_problem, value):
            if np.any(value != start):
                raise FloatingPointError('synthetic trial failure')
            return floor.grouped_loss_gradient(_problem, value)
        value, report = newton.refine_inner(problem, start, 1., fail_trial)
        np.testing.assert_array_equal(value, start)
        self.assertFalse(report['converged'])
        self.assertEqual(report['status'], 'numerical_refinement_rejection')
        self.assertEqual(report['counts']['grouped_loss_gradient_evaluations'], 2)
        self.assertEqual(report['counts']['backtracking_evaluations'], 1)
        self.assertEqual(report['final_gradient_norm'], report['initial_gradient_norm'])

    def test_rejected_finite_candidate_remains_rejected_and_can_be_independently_checked(self):
        h, z, y, s = np.ones((1, 1)), np.full((1, 3), 1e18), np.array([0]), np.array([0])
        update, result = floor.solve_probability_floor(h, z, y, s, retain_candidate=True)
        self.assertIsNone(update)
        self.assertFalse(result['accepted'])
        self.assertEqual(result['status'], 'final_original_coordinate_gates_rejected')
        candidate = result['terminal_candidate_audit']
        self.assertTrue(candidate['available'])
        self.assertFalse(candidate['accepted'])
        self.assertTrue(candidate['not_model_installed'])
        checked = original_space_dual(h, z, y, s, np.asarray(candidate['update']), result['multiplier'])
        self.assertFalse(checked['F64_probability_gate'])
        self.assertGreater(checked['original_complete_vocabulary_nll'], checked['alpha'])

    def test_refinement_input_validation_and_complete_accounting(self):
        h, z, y, s = np.eye(2), np.zeros((2, 3)), np.array([0, 1]), np.array([0, 1])
        for options in [{'refinement_max_steps': -1}, {'refinement_max_steps': True},
                        {'refinement_max_cg_iterations': 0}, {'refinement_max_backtracks': 0},
                        {'refinement_armijo': .5}, {'refinement_armijo': float('nan')},
                        {'retain_candidate': 1}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                floor.solve_probability_floor(h, z, y, s, **options)
        update, record = floor.solve_probability_floor(h, z, y, s)
        self.assertTrue(record['accepted'], record)
        counts, trace = record['counts'], record['inner_trace']
        self.assertEqual(counts['refinement_calls'], counts['inner_solves'])
        for name in trace[0]['refinement']['counts']:
            self.assertEqual(counts['refinement_'+name], sum(item['refinement']['counts'][name] for item in trace))
        self.assertEqual(counts['grouped_loss_gradient_evaluations'], counts['lbfgs_objective_gradient_evaluations']
                         +counts['inner_solves']+counts['refinement_grouped_loss_gradient_evaluations'])
        self.assertLessEqual(counts['refinement_hvp_evaluations'], record['maximum_refinement_hvp_evaluations'])
        self.assertLessEqual(counts['grouped_loss_gradient_evaluations'], record['maximum_grouped_loss_gradient_evaluations'])
        self.assertEqual(record['rho'], .95)
        self.assertEqual(record['options']['stationarity_tolerance'], 1e-7)
        self.assertEqual(record['options']['relative_gap_tolerance'], 1e-6)
        self.assertEqual(counts['network_forward_calls'], 0)
        self.assertEqual(counts['network_backprop_calls'], 0)


if __name__ == '__main__':
    unittest.main()

