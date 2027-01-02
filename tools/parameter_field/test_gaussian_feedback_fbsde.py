"""Checks the actual coupled generator, not just repeated field values."""

import json
import subprocess
import sys
import unittest

import numpy as np

from gaussian_decoupling_field import GaussianField, fit_readout
from gaussian_feedback_fbsde import GaussianFeedbackField


def example():
    base = GaussianField([[-0.6, 0.4], [0.3, -0.5], [1.1, 0.8]], [1, 2, 0.8],
                         [[0.2, 0.7], [1.2, -0.4], [-0.3, 1.1]], 0.8, 0.6, 0.7, 1.2)
    return GaussianFeedbackField(base, [[0.2, -0.1], [0.05, 0.3]])


class GaussianFeedbackTests(unittest.TestCase):
    def test_fully_coupled_pde_and_missing_driver_failure(self):
        field = example()
        x = np.array([[0.1, -0.2], [-0.7, 0.6], [1.1, 0.9]])
        t, h, h2 = 0.4, 2e-5, 2e-4
        values = field.coefficients(t, x)
        dt = (field.coefficients(t + h, x)['value'] -
              field.coefficients(t - h, x)['value']) / (2 * h)
        jac = np.zeros((len(x), 4, 2))
        laplace = np.zeros((len(x), 4))
        for d in range(2):
            shift = np.zeros_like(x)
            shift[:, d] = h
            jac[:, :, d] = (field.coefficients(t, x + shift)['value'] -
                            field.coefficients(t, x - shift)['value']) / (2 * h)
            shift[:, d] = h2
            laplace += (field.coefficients(t, x + shift)['value'] - 2 * values['value'] +
                        field.coefficients(t, x - shift)['value']) / h2**2
        transport = np.einsum('nqd,nd->nq', jac, values['drift'])
        without_driver = dt + 0.5 * field.base.sigma**2 * laplace + transport
        np.testing.assert_allclose(without_driver + values['driver'], 0, atol=2e-7)
        self.assertGreater(np.linalg.norm(without_driver), 0.01)
        np.testing.assert_allclose(values['z'], field.base.sigma * jac,
                                   rtol=2e-9, atol=2e-10)

    def test_direct_fit_changes_semantic_force_without_changing_solver(self):
        field = example()
        rng = np.random.default_rng(21)
        x, y = rng.normal(size=(40, 2)), rng.normal(size=(40, 2))
        candidate, report = fit_readout(field.base, x, y, 1e-3)
        after = field.with_base(candidate)
        probe = np.array([[0.1, -0.2], [0.5, 0.3]])
        before_value, after_value = field.evaluate(0, probe), after.evaluate(0, probe)
        np.testing.assert_array_equal(before_value['control_u'], after_value['control_u'])
        semantic_change = after_value['semantic_u'] - before_value['semantic_u']
        expected_force = semantic_change @ field.feedback_matrix.T
        np.testing.assert_allclose(after_value['drift'] - before_value['drift'], expected_force,
                                   atol=1e-15)
        self.assertGreater(np.linalg.norm(expected_force), 1e-3)
        self.assertEqual(report['gradient_optimizer_steps'], 0)

    def test_feedback_is_not_identified_by_input_output_pairs(self):
        field = example()
        zero = GaussianFeedbackField(field.base, np.zeros((2, 2)))
        x = [[0.3, -0.2], [-0.8, 0.6]]
        np.testing.assert_array_equal(field.evaluate(0, x)['semantic_u'],
                                      zero.evaluate(0, x)['semantic_u'])
        self.assertGreater(np.linalg.norm(field.evaluate(0, x)['drift'] -
                                          zero.evaluate(0, x)['drift']), 1e-3)
        np.testing.assert_array_equal(zero.coefficients(0, x)['driver'], np.zeros((2, 4)))

    def test_strict_identity_and_cold_loading(self):
        field = example()
        obj = field.to_dict()
        with self.assertRaises(ValueError):
            GaussianField.from_dict(obj)
        bad = dict(obj, family='gaussian-mixture-analytic-fbsde-v1')
        with self.assertRaises(ValueError):
            GaussianFeedbackField.from_dict(bad)
        for matrix in ([[1, 2]], [[True, False], [False, True]], [[float('inf'), 0], [0, 0]]):
            with self.assertRaises(ValueError):
                GaussianFeedbackField(field.base, matrix)
        code = ('import json,sys; from gaussian_feedback_fbsde import GaussianFeedbackField; '
                'f=GaussianFeedbackField.from_json(sys.stdin.read()); '
                'print(json.dumps({k:v.tolist() for k,v in '
                'f.coefficients(0.3,[[0.1,-0.2]]).items()},sort_keys=True))')
        result = subprocess.run([sys.executable, '-B', '-c', code], input=field.to_json(),
                                text=True, capture_output=True, check=True)
        expected = {k: v.tolist() for k, v in field.coefficients(0.3, [[0.1, -0.2]]).items()}
        self.assertEqual(json.loads(result.stdout), expected)


if __name__ == '__main__':
    unittest.main()
