"""Independent finite examples for the diagnostic identities; no Torch needed."""

import unittest
import numpy as np
from diagnostic_math import mode_accounting, signed_differences, repeat_spread


class DiagnosticAlgebraTests(unittest.TestCase):
    def test_mode_bias_is_not_curvature_and_zero_step_is_accounted(self):
        pg = np.array([-2.0, -3.0])
        bias = np.array([8e-5, -3e-5])
        step = np.array([0.002, -0.001])
        nonlinear = np.array([4e-6, -5e-6])
        varying_mode_error = np.array([1e-6, 2e-6])
        ag = pg + step + nonlinear
        ai = ag + bias + varying_mode_error
        result = mode_accounting(pg, pg + bias, ag, ai, step)
        np.testing.assert_allclose(result["vectors"]["same_grad_mode_remainder"], nonlinear, atol=1e-15)
        np.testing.assert_allclose(result["vectors"]["same_inference_mode_remainder"],
                                   nonlinear + varying_mode_error, atol=1e-15)
        np.testing.assert_allclose(result["vectors"]["cross_mode_remainder_using_current_grad_parent"],
                                   bias + nonlinear + varying_mode_error, atol=1e-15)
        self.assertLess(max(result["identity_roundoff_norms"].values()), 1e-15)
        zero = mode_accounting(pg, pg + bias, pg, pg + bias, np.zeros(2))
        np.testing.assert_array_equal(zero["vectors"]["same_inference_mode_remainder"], np.zeros(2))
        np.testing.assert_allclose(zero["vectors"]["cross_mode_remainder_using_current_grad_parent"], bias, atol=1e-15)

    def test_signed_difference_corrects_non_symmetric_installed_steps(self):
        f0 = np.array([-2., -3.])
        jacobian = np.array([2., -1.])
        quadratic = np.array([3., 4.])
        up, um, h = 0.11, -0.09, 0.1
        fp = f0 + jacobian * up + quadratic * up**2
        fm = f0 + jacobian * um + quadratic * um**2
        result = signed_differences(f0, fp, fm, jacobian * up, jacobian * um,
                                    h, up**2, um**2)
        np.testing.assert_allclose(
            result["vectors"]["even_remainder_after_installation_asymmetry_correction"],
            quadratic * (up**2 + um**2), atol=1e-14)
        # Omitting J(up+um) would introduce a first-order term into the even difference.
        self.assertGreater(np.linalg.norm((fp + fm - 2*f0) - quadratic*(up**2 + um**2)), 0.01)
        self.assertFalse(result["curvature_bound_claim"])

    def test_repeated_zero_uses_first_without_selection(self):
        values = [[-2., -3.], [-2. + 1e-5, -3.], [-2., -3. - 2e-5]]
        result = repeat_spread(values)
        self.assertEqual(result["baseline"], values[0])
        self.assertAlmostEqual(result["maximum_difference_norm"], 2e-5, places=14)


if __name__ == "__main__":
    unittest.main()
