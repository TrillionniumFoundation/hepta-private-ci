"""Independent constrained-field tests; no model initialization or training."""
from dataclasses import replace
import unittest
import numpy as np
from .field_edit import ConstraintError, HardConstraintField, graph_metric, shared_role_design


class FieldEditTests(unittest.TestCase):
    def problem(self):
        features = np.array([[1., -.5], [.25, 1.], [1., .75], [-.5, 1.], [1., 1.], [1., -1.]])
        design = shared_role_design(features, [0, 0, 1, 1, 2, 2], 3)
        prior = np.arange(16, dtype=np.float64).reshape(8, 2) / 32
        truth = prior + np.sin(np.arange(16, dtype=np.float64)).reshape(8, 2) / 5
        metric = graph_metric(4, 2, [(0, 1, .5), (0, 2, 1.), (1, 3, 2.)], .75)
        return design, design @ truth, prior, metric

    def test_shared_base_roles_and_independent_kkt(self):
        c, target, prior, metric = self.problem()
        field = HardConstraintField(prior, metric)
        result = field.edit(c, target)
        np.testing.assert_allclose(c @ field.weights, target, rtol=0, atol=2e-14)
        # Independent saddle-point system checks the metric minimizer.
        kkt = np.block([[metric, c.T], [c, np.zeros((len(c), len(c)))]])
        right = np.vstack((np.zeros_like(prior), target - c @ prior))
        delta = np.linalg.solve(kkt, right)[:len(prior)]
        np.testing.assert_allclose(field.weights - prior, delta, rtol=0, atol=3e-14)
        # A feasible null-space perturbation must increase the stated energy.
        _, _, vt = np.linalg.svd(c, full_matrices=True)
        perturbation = vt[-1, :, None] * np.array([[.7, -.4]])
        actual = field.weights - prior
        self.assertGreater(np.trace((actual + perturbation).T @ metric @ (actual + perturbation)),
                           result.diagnostics['prior_energy'])
        self.assertEqual(result.diagnostics['constraint_rank'], 6)
        self.assertEqual(result.diagnostics['unconstrained_dimensions_per_output'], 2)

    def test_batch_sequential_permuted_duplicate_constraints(self):
        c, target, prior, metric = self.problem()
        batch = HardConstraintField(prior, metric)
        batch.edit(c, target)
        for order in ([0, 1, 2, 3, 4, 5], [5, 3, 1, 4, 0, 2], [2, 0, 4, 1, 3, 5]):
            sequential = HardConstraintField(prior, metric)
            for i in order:
                before = sequential.constraints @ sequential.weights
                proposal = sequential.edit(c[i:i + 1], target[i:i + 1])
                np.testing.assert_allclose(sequential.constraints[:-1] @ sequential.weights,
                                           before, rtol=0, atol=3e-14)
                self.assertLessEqual(proposal.diagnostics['actual_protected_drift'], 3e-14)
            np.testing.assert_allclose(sequential.weights, batch.weights, rtol=0, atol=3e-14)
            again = sequential.edit(c[[2, 0]], target[[2, 0]])
            self.assertEqual(again.diagnostics['added_rank'], 0)
            np.testing.assert_allclose(sequential.weights, batch.weights, rtol=0, atol=3e-14)

    def test_conflict_and_capacity_reject_without_state_change(self):
        field = HardConstraintField(np.zeros((3, 2)))
        field.edit(np.eye(3), np.array([[1., 2.], [3., 4.], [5., 6.]]))
        state = (field.weights, field.constraints, field.targets, field.generation)
        with self.assertRaises(ConstraintError):
            field.edit([[1., 0., 0.]], [[2., 2.]])
        self.assertIs(field.weights, state[0])
        self.assertIs(field.constraints, state[1])
        self.assertIs(field.targets, state[2])
        self.assertEqual(field.generation, state[3])
        same = field.edit([[1., 0., 0.]], [[1., 2.]])
        self.assertEqual(same.diagnostics['unconstrained_dimensions_per_output'], 0)

    def test_stale_foreign_and_modified_proposal(self):
        field = HardConstraintField(np.zeros((2, 1)))
        proposal = field.propose([[1., 0.]], [[2.]])
        other = HardConstraintField(np.zeros((2, 1)))
        with self.assertRaises(ConstraintError):
            other.accept(proposal)
        changed = replace(proposal, weights=proposal.weights + 1.)
        with self.assertRaises(ConstraintError):
            field.accept(changed)
        self.assertEqual(field.generation, 0)
        mutable_copy = np.array(proposal.weights)
        field.accept(replace(proposal, weights=mutable_copy))
        mutable_copy[:] = 999.
        np.testing.assert_array_equal(field.weights, proposal.weights)
        with self.assertRaises(AttributeError):
            field.atol = 100.
        with self.assertRaises(ConstraintError):
            field.accept(proposal)
        with self.assertRaises(ValueError):
            field.weights.flags.writeable = True
        with self.assertRaises(ValueError):
            proposal.constraints.flags.writeable = True

    def test_near_singular_and_zero_design(self):
        field = HardConstraintField(np.zeros((2, 1)), rcond=1e-10)
        with self.assertRaises(ConstraintError):
            field.edit([[1., 0.], [0., 1e-14]], [[1.], [1.]])
        self.assertEqual(field.generation, 0)
        zero = field.edit([[0., 0.]], [[0.]])
        self.assertEqual(zero.diagnostics['constraint_rank'], 0)
        with self.assertRaises(ConstraintError):
            field.edit([[0., 0.]], [[1.]])
        resolvable = HardConstraintField(np.zeros((2, 1)), rcond=1e-16)
        resolvable.edit([[1., 0.], [0., 1e-14]], [[1.], [1e-14]])
        np.testing.assert_allclose(resolvable.weights, np.ones((2, 1)), rtol=0, atol=1e-14)

    def test_materialized_candidate_rounding_and_energy(self):
        field = HardConstraintField([[1e16], [0.]], atol=1e-12, rtol=0.)
        # Exact real update [1,-1] would satisfy this request; adding it to a
        # 1e16 prior erases its first component and must fail actual replay.
        with self.assertRaises(ConstraintError):
            field.edit([[1., 1.], [1., -1.]], [[1e16], [1e16 + 2.]])
        self.assertEqual(field.generation, 0)
        bounded = HardConstraintField([[0.], [0.]], max_step_energy=.49)
        with self.assertRaises(ConstraintError):
            bounded.edit([[1., 1.]], [[1.]])
        self.assertEqual(bounded.generation, 0)
        accepted = HardConstraintField([[0.], [0.]], max_step_energy=.51)
        result = accepted.edit([[1., 1.]], [[1.]])
        self.assertAlmostEqual(result.diagnostics['step_energy'], .5)

    def test_invalid_contract_inputs(self):
        for metric in ([[1., 1.], [0., 1.]], [[1., 0.], [0., -1.]], [[1., 0.], [0., 0.]]):
            with self.assertRaises(ValueError):
                HardConstraintField(np.zeros((2, 1)), metric)
        for value in (np.nan, np.inf, -1., True):
            with self.assertRaises(ValueError):
                HardConstraintField(np.zeros((2, 1)), atol=value)
        field = HardConstraintField(np.zeros((2, 1)))
        for c, target in (([[np.nan, 0.]], [[0.]]), ([[1., 0.]], [[np.inf]]),
                          ([[1. + 1j, 0.]], [[0.]]), ([[1., 0.]], [[True]]),
                          ([[1., 0.]], [[0., 1.]]), (np.empty((0, 2)), np.empty((0, 1)))):
            with self.assertRaises(ValueError):
                field.propose(c, target)
        for roles in ([True], [-1], [2], [0.5]):
            with self.assertRaises(ValueError):
                shared_role_design([[1., 2.]], roles, 2)
        for edge in ((0, 0, 1.), (0, 4, 1.), (0, 1, -1.), (True, 1, 1.)):
            with self.assertRaises(ValueError):
                graph_metric(3, 2, [edge])


if __name__ == '__main__':
    unittest.main()
