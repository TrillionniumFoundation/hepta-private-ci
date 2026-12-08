"""Check the certificate boundary using the actual pinned state producer."""

import unittest

import numpy as np

from experiment import control_model, pinned_inputs
from gain import certificate, gru_gain, validate_state


class ActualKernelGainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, cls.module = pinned_inputs()

    def test_exact_scalar_half_gate(self):
        model = control_model(self.module, "gru", 1, [[1.0]])
        result = certificate(gru_gain(model), [1], "3/4")
        self.assertEqual(result["matrix"], [["3/4"]])
        self.assertTrue(result["passes"])

    def test_row_vector_orientation_and_weighted_certificate(self):
        model = control_model(self.module, "gru", 2, [[0.0, 4.0], [0.0, 0.0]])
        result = certificate(gru_gain(model), [1, 4], "3/4")
        self.assertEqual(result["matrix"], [["1/2", "0"], ["1", "1/2"]])
        self.assertEqual(result["ordinary_max_row_sum"], "3/2")
        self.assertEqual(result["Av"], ["1/2", "3"])
        self.assertTrue(result["passes"])
        state = model.observe(np.zeros((1, 1)), {"fast": np.array([[1.0, 0.0]])})
        np.testing.assert_allclose(state["fast"], [[0.5, 0.5 * np.tanh(2.0)]], rtol=0, atol=1e-15)

    def test_actual_bistable_near_zero_expansion(self):
        model = control_model(self.module, "gru", 1, [[4.0]])
        result = certificate(gru_gain(model), [1], "999/1000")
        self.assertFalse(result["passes"])
        self.assertEqual(result["matrix"], [["3/2"]])
        state = model.observe(np.zeros((1, 1)), {"fast": np.array([[0.1]])})
        self.assertGreater(float(state["fast"][0, 0] / 0.1), 1.4)
        validate_state(state, 1)

    def test_executed_diagonal_saturation_preserves_distinct_states(self):
        model = control_model(self.module, "diag_ssm", 1, decay=50.0)
        np.testing.assert_array_equal(self.module.sigmoid(model.params["decay"]), [1.0])
        before = np.array([[0.0], [1.0]])
        after = model.observe(np.zeros((2, 1)), {"fast": before})
        np.testing.assert_array_equal(after["fast"], before)

    def test_generic_gate_bound_is_only_inconclusive(self):
        model = control_model(self.module, "gru", 2)
        result = certificate(gru_gain(model), [1, 1], "999/1000")
        self.assertFalse(result["passes"])
        self.assertEqual(result["meaning"], "inconclusive")
        self.assertEqual(result["gate_bound"], "generic_0_to_1")

    def test_invalid_weights_domain_and_certificate_are_rejected(self):
        model = control_model(self.module, "gru", 1, [[1.0]])
        with self.assertRaises(ValueError):
            certificate(gru_gain(model), [0], "3/4")
        with self.assertRaises(ValueError):
            certificate(gru_gain(model), [1], 1)
        with self.assertRaises(ValueError):
            validate_state({"fast": np.array([[1.01]])}, 1)
        with self.assertRaises(ValueError):
            validate_state({"fast": np.array([[np.nan]])}, 1)
        model.params["Un"][0, 0] = np.inf
        with self.assertRaises(ValueError):
            gru_gain(model)


if __name__ == "__main__":
    unittest.main()
