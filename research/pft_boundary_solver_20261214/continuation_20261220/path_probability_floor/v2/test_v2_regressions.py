"""Independent tiny original-coordinate references; synthetic arrays only."""
import math
import unittest
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp, softmax
from threadpoolctl import threadpool_limits
import path_probability_floor as floor


def fixture(which=0):
    if which == 0:
        h = np.array([[.2, 1., -.4], [1., .1, .8]])
        p = np.array([[1., -1., 0.]])
        q = np.array([[2., .3, .1], [.3, 1.5, .2], [.1, .2, 1.1]])
        z = np.array([[.1, .2, -.1, .3], [-.2, .3, .1, -.1]])
        y, s = np.array([0, 2]), np.array([0, 2])
    else:
        h = np.array([[1., 0., 0., .2], [0., 1., 0., -.2], [0., 0., 1., .3]])
        p = np.array([[0., 0., 0., 1.]])
        q = np.diag([1., 2., 3., 4.])+.2*np.ones((4, 4))
        z = np.array([[.2, -.1, .3, .1, 0.], [.1, .2, -.3, 0., .4], [-.3, .2, 0., .1, -.1]])
        y, s = np.array([0, 1, 0]), np.array([0, 1])
    return h, z, y, s, p, q


def original_reference(h, z, y, s, p, q):
    """Independent full-vocabulary loss in original U; no lift or frozen group."""
    shape = (h.shape[1], len(s))
    columns = np.array([list(s).index(target) for target in y])

    def loss_and_gradient(flat):
        value = z.copy()
        value[:, s] += h@flat.reshape(shape)
        probabilities = softmax(value, axis=1)
        loss = float(np.sum(logsumexp(value, axis=1)-value[np.arange(len(y)), y]))
        derivative = probabilities[:, s].copy()
        derivative[np.arange(len(y)), columns] -= 1.
        return loss, (h.T@derivative).ravel()

    def energy_and_gradient(flat):
        update = flat.reshape(shape)
        qu = q@update
        return float(np.sum(update*qu)/2), qu.ravel()

    constraints = [{'type': 'ineq', 'fun': lambda x: -math.log(.95)-loss_and_gradient(x)[0],
                    'jac': lambda x: -loss_and_gradient(x)[1]}]
    if len(p):
        linear = np.kron(p, np.eye(len(s)))
        constraints.append({'type': 'eq', 'fun': lambda x: linear@x, 'jac': lambda x: linear})
    result = minimize(energy_and_gradient, np.zeros(np.prod(shape)), jac=True, method='SLSQP',
                      constraints=constraints, options={'ftol': 1e-12, 'maxiter': 3000})
    return result, loss_and_gradient


class WholePathFloorChecks(unittest.TestCase):
    def test_original_coordinate_SLSQP_references(self):
        with threadpool_limits(limits=1):
            for which in (0, 1):
                with self.subTest(fixture=which):
                    h, z, y, s, p, q = fixture(which)
                    update, result = floor.solve_probability_floor(h, z, y, s, p, q)
                    self.assertTrue(result['accepted'], result)
                    reference, loss = original_reference(h, z, y, s, p, q)
                    self.assertTrue(reference.success, reference.message)
                    self.assertLessEqual(loss(reference.x)[0], -math.log(.95)+1e-9)
                    self.assertAlmostEqual(result['energy'], reference.fun, delta=3e-6*max(1., reference.fun))
                    np.testing.assert_allclose(update, reference.x.reshape(update.shape), rtol=1e-4, atol=2e-5)
                    self.assertLessEqual(result['original_full_vocabulary_loss'], -math.log(.95))
                    self.assertTrue(all(value > .5 for value in result['conditional_target_probabilities_F64']))
                    self.assertLessEqual(result['relative_duality_gap'], 1e-6)
                    counts = result['counts']
                    trace = result['inner_trace']
                    self.assertEqual(counts['inner_solves'], len(trace))
                    self.assertEqual(counts['lbfgs_objective_gradient_evaluations'],
                                     sum(item['objective_gradient_evaluations'] for item in trace))
                    self.assertEqual(counts['lbfgs_objective_requests'], sum(item['objective_requests'] for item in trace))
                    self.assertEqual(counts['grouped_loss_gradient_evaluations'],
                                     counts['lbfgs_objective_gradient_evaluations']+counts['inner_solves']
                                     +counts['refinement_grouped_loss_gradient_evaluations'])
                    self.assertEqual(counts['lower_diagnostic_evaluations'], counts['inner_solves']+1)
                    self.assertEqual(counts['full_vocabulary_loss_gradient_evaluations'], 2)
                    self.assertEqual(counts['lbfgs_callback_iterations'], counts['lbfgs_reported_iterations'])
                    self.assertEqual(counts['network_backprop_calls'], 0)

    def test_analytic_gradient_finite_difference_and_Q_orientation(self):
        h, z, y, s, p, q = fixture()
        problem = floor.prepare_problem(h, z, y, s, p, q)
        np.testing.assert_allclose(problem.lift.T@q@problem.lift, np.eye(problem.lift.shape[1]), atol=1e-12)
        np.testing.assert_allclose(p@problem.lift, 0., atol=1e-12)
        value = np.arange(problem.lift.shape[1]*len(s), dtype=float).reshape(-1, len(s))*.08
        multiplier = 3.4
        _, gradient, _, _ = floor.grouped_loss_gradient(problem, value)
        analytic = value+multiplier*gradient
        finite = np.empty_like(value)
        step = 1e-6
        for index in np.ndindex(value.shape):
            plus, minus = value.copy(), value.copy()
            plus[index] += step
            minus[index] -= step
            fp = np.sum(plus*plus)/2+multiplier*floor.grouped_loss_gradient(problem, plus)[0]
            fm = np.sum(minus*minus)/2+multiplier*floor.grouped_loss_gradient(problem, minus)[0]
            finite[index] = (fp-fm)/(2*step)
        np.testing.assert_allclose(analytic, finite, rtol=1e-7, atol=2e-8)

    def test_full_50304_vocabulary_matches_frozen_group(self):
        rng = np.random.default_rng(827)
        h = np.array([[1., .3, -.2], [.4, 1., .1]])
        z = rng.normal(size=(2, 50304))+np.array([[100.], [-70.]])
        y, s = np.array([300, 0]), np.array([0, 300, 50303])
        problem = floor.prepare_problem(h, z, y, s, np.array([[0., 0., 1.]]), np.diag([1., 2., 3.]))
        value = rng.normal(size=(problem.lift.shape[1], len(s)))
        grouped, gradient, _, ce = floor.grouped_loss_gradient(problem, value)
        full, original_gradient, full_ce = floor.full_loss_gradient(problem, problem.lift@value)
        self.assertAlmostEqual(grouped, full, delta=1e-11)
        np.testing.assert_allclose(ce, full_ce, atol=1e-11)
        np.testing.assert_allclose(gradient, problem.lift.T@original_gradient, atol=1e-12)

    def test_closed_scalar_solution_and_exact_q_upper_bound(self):
        h, z, y, s, q = np.ones((1, 1)), np.zeros((1, 3)), np.array([0]), np.array([0]), np.array([[2.]])
        update, result = floor.solve_probability_floor(h, z, y, s, metric=q)
        self.assertTrue(result['accepted'], result)
        optimum = math.log(2*.95/(1-.95))
        self.assertAlmostEqual(float(update[0, 0]), optimum, delta=2e-6)
        stronger_exact_q = math.log(2*.97/(1-.97))
        self.assertLessEqual(result['energy'], stronger_exact_q**2)
        self.assertLessEqual(result['best_dual_lower_diagnostic'], optimum**2+1e-9)

    def test_zero_already_feasible_zero_rank_rejection_and_protection_rank(self):
        h, z, y, s = np.eye(2), np.array([[10., 0., -1.], [9., 0., -1.]]), np.array([0, 0]), np.array([0])
        update, result = floor.solve_probability_floor(h, z, y, s, protection=np.eye(2))
        self.assertTrue(result['accepted'], result)
        self.assertEqual(result['energy'], 0.)
        self.assertEqual(result['counts']['inner_solves'], 0)
        np.testing.assert_array_equal(update, np.zeros((2, 1)))
        rejected, record = floor.solve_probability_floor(np.zeros((2, 2)), np.zeros((2, 3)), y, s)
        self.assertIsNone(rejected)
        self.assertIn('zero_target_rank', record['status'])
        self.assertTrue(record['exact_zero_protected_effect'])
        self.assertFalse(record['general_infeasibility_proven'])
        duplicate = np.array([[1., 0., 0.], [2., 0., 0.]])
        problem = floor.prepare_problem(np.array([[1., 1., 0.], [2., 0., 1.]]), np.zeros((2, 3)), y, s, duplicate)
        self.assertEqual(problem.reduction['protection_spectrum']['rank'], 1)
        self.assertEqual(problem.lift.shape[1], 2)
        np.testing.assert_allclose(duplicate@problem.lift, 0., atol=1e-12)

    def test_input_and_parameter_errors(self):
        h, z, y, s = np.eye(2), np.zeros((2, 3)), np.array([0, 1]), np.array([0, 1])
        variants = [
            {'hidden': np.array([[np.nan, 0.], [0., 1.]])},
            {'logits': np.full((2, 3), np.inf)},
            {'protection': np.array([[0., np.nan]])},
            {'metric': np.array([[1., 2.], [2., 1.]])},
            {'metric': np.array([[1., 1.], [0., 1.]])},
            {'metric': np.array([[np.nan, 0.], [0., 1.]])},
            {'protection': np.zeros((1, 3))},
            {'writable': np.array([0, 1, 2])},
            {'writable': np.array([0, 0])},
            {'writable': np.array([0, 2])},
            {'targets': np.array([0., 1.])},
            {'targets': np.array([0, 3])},
            {'rho': 0.}, {'rho': 1.}, {'rho': np.nan}, {'rank_rtol': 0.}
        ]
        for change in variants:
            with self.subTest(change=change):
                args = {'hidden': h, 'logits': z, 'targets': y, 'writable': s, **change}
                with self.assertRaises(ValueError):
                    floor.prepare_problem(**args)
        for options in [{'inner_maxfun': 0}, {'inner_maxiter': True}, {'max_bisections': -1},
                        {'max_lambda': .5}, {'inner_gtol': 0.}, {'inner_ftol': -1.},
                        {'relative_gap_tolerance': np.nan}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                floor.solve_probability_floor(h, z, y, s, **options)

    def test_bounded_rejection_and_hard_evaluation_counters(self):
        h, z, y, s = np.ones((2, 1)), np.zeros((2, 3)), np.array([0, 1]), np.array([0, 1])
        update, record = floor.solve_probability_floor(h, z, y, s, max_lambda=4.,
                                                       max_bracket_steps=3, max_bisections=0)
        self.assertIsNone(update)
        self.assertFalse(record['general_infeasibility_proven'])
        self.assertIn('bounded_multiplier_search', record['status'])
        self.assertEqual(record['counts']['inner_solves'], 3)
        limited, counts = floor.solve_probability_floor(np.eye(2), z, y, s,
                                                        max_bracket_steps=2, max_bisections=0,
                                                        inner_maxfun=1, inner_maxiter=1)
        self.assertIsNone(limited)
        self.assertEqual(counts['counts']['inner_solves'], 2)
        self.assertEqual(counts['counts']['lbfgs_objective_gradient_evaluations'], 2)
        self.assertEqual(counts['counts']['inner_budget_exhaustions'], 2)
        self.assertEqual(counts['counts']['lbfgs_objective_requests'], 4)
        self.assertEqual(counts['counts']['grouped_loss_gradient_evaluations'],
                         4+counts['counts']['refinement_grouped_loss_gradient_evaluations'])
        self.assertEqual(counts['counts']['lower_diagnostic_evaluations'], 2)
        self.assertFalse(counts['general_infeasibility_proven'])


if __name__ == '__main__':
    unittest.main()

