"""Reject complex observations before casting or advancing the numeric flow."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
import warnings
import numpy as np


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HERE = Path(__file__).resolve().parent
MODEL = load('real_input_parameter_flow', HERE / 'model.py')


class RealInputTests(unittest.TestCase):
    def setUp(self):
        self.flow = MODEL.ParameterFlow()
        self.theta = np.tile(MODEL.HX.BASE, (2, 1))
        self.inputs = np.array([-.2, .1])

    def assert_rejected_without_warning(self, operation):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            with self.assertRaises(ValueError):
                operation()
        self.assertEqual(caught, [])

    def test_complex_parameters_and_inputs_stop_before_financial_evaluation(self):
        with patch.object(MODEL, 'financial_channels', side_effect=AssertionError('flow entered')) as spy:
            for imaginary in (0., .1):
                self.assert_rejected_without_warning(
                    lambda: self.flow.forward(self.theta.astype(complex) + imaginary * 1j, self.inputs))
                self.assert_rejected_without_warning(
                    lambda: self.flow.forward(self.theta, self.inputs.astype(complex) + imaginary * 1j))
            spy.assert_not_called()

    def test_complex_target_stops_before_forward_for_both_gradient_modes(self):
        target = np.full((2, 3), .4 + .1j)
        with patch.object(self.flow, 'forward', side_effect=AssertionError('flow entered')) as spy:
            for gradient in (False, True):
                self.assert_rejected_without_warning(
                    lambda: self.flow.loss(self.theta, self.inputs, target, gradient=gradient))
            spy.assert_not_called()

    def test_complex_renewal_arguments_stop_before_matrix_exponential(self):
        with patch.object(MODEL, 'expm', side_effect=AssertionError('expm entered')) as spy:
            self.assert_rejected_without_warning(
                lambda: MODEL.renewal_step(np.array([.2, .3, .4]) + .1j, [.3, .8], .2, True))
            self.assert_rejected_without_warning(
                lambda: MODEL.renewal_step([.2, .3, .4], np.array([.3, .8]) + .1j, .2, True))
            self.assert_rejected_without_warning(
                lambda: MODEL.renewal_step([.2, .3, .4], [.3, .8], .2 + 0j, True))
            spy.assert_not_called()

    def test_complex_step_stops_before_boundary_evaluation(self):
        with patch.object(MODEL.HX, 'evaluate', side_effect=AssertionError('boundary entered')) as spy:
            self.assert_rejected_without_warning(lambda: MODEL.ParameterFlow(.2 + 0j))
            spy.assert_not_called()

    def test_wrapped_gauge_flows_keep_real_target_and_input_contract(self):
        time = load('real_input_time_gauge', HERE.parent / 'parameter_gauge_20261230/gauge.py')
        feature = load('real_input_feature_gauge', HERE.parent / 'feature_gauge_20261230/gauge.py')
        for flow in (time.GaugeFlow(1.), feature.FeatureFlow()):
            eta = flow.chart.from_theta(self.theta)
            self.assert_rejected_without_warning(
                lambda: flow.loss(eta, self.inputs, np.full((2, 3), .4 + .1j), gradient=True))
            self.assert_rejected_without_warning(
                lambda: flow.forward(eta, self.inputs.astype(complex) + .1j))

    def test_valid_real_path_keeps_finite_full_gradients(self):
        result = self.flow.loss(self.theta, self.inputs, np.full((2, 3), .4), gradient=True)
        self.assertEqual(result['gradient'].shape, (2, 9))
        self.assertEqual(result['input_gradient'].shape, (2,))
        for name in ('outputs', 'state', 'prediction', 'gradient', 'input_gradient', 'initial_gradient'):
            self.assertTrue(np.isfinite(result[name]).all(), name)
        self.assertGreaterEqual(result['loss'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
