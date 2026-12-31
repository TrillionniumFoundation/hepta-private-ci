"""Scalar boundary regressions; no model, fit, or scientific panel is run."""
from decimal import Decimal
from fractions import Fraction
import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import warnings
import numpy as np

from . import completion_readout as completion
from . import margin_readout as margin
from . import mergeable_readout as mergeable
from . import metric_margin_readout as metric
from . import observable_readout as observable
from . import summary_transport as transport
from .scalar_inputs import _nonnegative, _positive


class FloatOnly:
    def __float__(self):
        return .5


class DecompositionReached(RuntimeError):
    pass


class ScalarInputTests(unittest.TestCase):
    def reject_quietly(self, call):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            with self.assertRaises(ValueError):
                call()
        self.assertEqual(caught, [])

    def quiet(self, call):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = call()
        self.assertEqual(caught, [])
        return result

    def nonreal_inputs(self):
        return (
            .5+2j, np.complex64(.5+2j), np.complex128(.5+2j),
            np.complex128(.5+0j), np.array(.5+2j), np.array(.5+0j),
            True, False, np.bool_(True), np.bool_(False),
            np.array(True), np.array(False), np.array([.5]),
            np.array([[.5]]), ".5", b".5", np.array(".5"),
            np.array(.5, dtype=object), None, FloatOnly(),
        )

    def nonfinite_inputs(self):
        return (
            float("nan"), float("inf"), -float("inf"),
            np.float32("nan"), np.float64("inf"), np.array(float("nan")),
            Decimal("NaN"), Decimal("Infinity"), Decimal("sNaN"),
            Decimal("1e4000"), 10**10000,
        )

    def positive_inputs(self):
        return (
            1, .5, np.int64(1), np.uint64(1), np.float16(.5),
            np.float32(.5), np.float64(.5), np.longdouble(.5),
            Fraction(1, 2), Decimal(".5"), np.array(.5), np.array(1),
        )

    def summary(self, residual=0.):
        return mergeable.Summary(np.ones((1, 1)), np.zeros((1, 2)),
                                 residual, (0,), "fixed")

    def test_positive_real_scalar_compatibility(self):
        guards = (_positive, margin._positive, transport._positive, _nonnegative,
                  observable._nonnegative)
        for guard in guards:
            for value in self.positive_inputs():
                with self.subTest(guard=guard.__module__, input_type=type(value).__name__):
                    result = self.quiet(lambda: guard(value, "control"))
                    self.assertIs(type(result), float)
                    self.assertEqual(result, float(value))
        for value in (0, 0., -0., np.float64(0), Fraction(0), Decimal("0"), np.array(0.)):
            self.assertEqual(self.quiet(lambda: _nonnegative(value, "control")), 0.)
            self.reject_quietly(lambda: _positive(value, "control"))
        for value in (-1, -.5, np.float64(-.5), Decimal("-.5"), np.array(-.5)):
            self.reject_quietly(lambda: _nonnegative(value, "control"))

    def test_nonreal_inputs_reject_before_conversion_without_warning(self):
        for guard in (margin._positive, transport._positive, observable._nonnegative):
            for value in self.nonreal_inputs():
                with self.subTest(guard=guard.__module__, input_type=type(value).__name__):
                    self.reject_quietly(lambda: guard(value, "control"))

    def test_nonfinite_and_overflow_inputs_reject_without_warning(self):
        for guard in (margin._positive, transport._positive, observable._nonnegative):
            for value in self.nonfinite_inputs():
                with self.subTest(guard=guard.__module__, input_type=type(value).__name__):
                    self.reject_quietly(lambda: guard(value, "control"))

    def test_summary_residual_reaches_all_existing_consumers(self):
        with patch.object(np.linalg, "qr", side_effect=AssertionError("QR must not run")):
            for value in self.nonreal_inputs()+self.nonfinite_inputs():
                summary = self.summary(value)
                self.reject_quietly(lambda: mergeable.objective(summary, np.zeros((2, 1))))
                self.reject_quietly(lambda: transport.transport(summary, [[1.]],
                    source_coordinate_id="fixed", target_coordinate_id="next"))
                self.reject_quietly(lambda: metric.minimum_metric_margin_patch(
                    summary, "fixed", [[2.], [0.]], [1.], 0, 1., 1.))
        for value in (*self.positive_inputs(), 0.):
            actual = self.quiet(lambda: mergeable.objective(self.summary(value), np.zeros((2, 1))))
            self.assertEqual(actual, float(value))

    def test_metric_public_scalar_channels_keep_real_noop_and_reject_nonreal(self):
        def invoke(parameters):
            return metric.minimum_metric_margin_patch(
                self.summary(), "fixed", [[2.], [0.]], [1.], 0, **parameters)
        defaults = dict(margin=1., ridge=1., max_update_norm=2., max_metric_energy=2.)
        with patch.object(np.linalg, "qr", side_effect=AssertionError("QR must not run")):
            for name in defaults:
                for value in self.nonreal_inputs()+self.nonfinite_inputs():
                    if value is None and name in ("max_update_norm", "max_metric_energy"):
                        continue
                    with self.subTest(parameter=name, input_type=type(value).__name__):
                        self.reject_quietly(lambda: invoke(dict(defaults, **{name: value})))
            self.quiet(lambda: invoke(dict(defaults, max_update_norm=None, max_metric_energy=None)))
            for value in self.positive_inputs():
                left, right, info = self.quiet(lambda: invoke(dict(defaults, margin=value, ridge=value)))
                np.testing.assert_array_equal(left, [0., 0.])
                np.testing.assert_array_equal(right, [0.])
                self.assertTrue(info["factorization_skipped_noop"])
                self.assertEqual(info["ridge"], float(value))
                self.assertEqual(info["requested_margin"], float(value))

    def test_completion_public_scalar_channels_preserve_noop_and_zero_drift(self):
        def invoke(parameters):
            return completion.completion_margin_patch(
                [[2.], [0.]], [[1.]], [0], query_ids=[0],
                coordinate_id="fixed", **parameters)
        defaults = dict(margin=1., max_update_norm=2., max_protected_drift=0.)
        with patch.object(np.linalg, "svd", side_effect=AssertionError("SVD must not run")):
            for name in defaults:
                for value in self.nonreal_inputs()+self.nonfinite_inputs():
                    if value is None and name in ("max_update_norm", "max_protected_drift"):
                        continue
                    with self.subTest(parameter=name, input_type=type(value).__name__):
                        self.reject_quietly(lambda: invoke(dict(defaults, **{name: value})))
            self.quiet(lambda: invoke(dict(defaults, max_update_norm=None, max_protected_drift=None)))
            for value in self.positive_inputs():
                left, right, info = self.quiet(lambda: invoke(dict(defaults, margin=value)))
                self.assertEqual(left.shape, (2, 0))
                self.assertEqual(right.shape, (1, 0))
                self.assertEqual(info["requested_margin"], float(value))
            for value in (0., np.float64(0), Decimal("0"), np.array(0.)):
                self.quiet(lambda: invoke(dict(defaults, max_protected_drift=value)))

    def test_solver_and_bound_scalars_reject_before_decomposition(self):
        log_probabilities = np.full((1, 2), -np.log(2.))
        operations = [
            ("recover.rcond", "svd", lambda x: mergeable.recover(self.summary(), rcond=x)),
            ("transport.ridge", "lstsq", lambda x: transport.ridge_recover(self.summary(), x)),
            ("transport.epsilon", "norm", lambda x: transport.perturbation_bound(
                self.summary(), np.zeros((2, 1)), ridge=1., drift_spectral_bound=x,
                evidence_scope="fixed-interface-control")),
        ]
        for name in ("rcond", "atol", "rtol", "normalization_tolerance"):
            operations.append(("observable."+name, "svd",
                lambda x, parameter=name: observable.solve_observable_readout(
                    [[1.]], log_probabilities, **{parameter: x})))
        for name, method, operation in operations:
            with self.subTest(parameter=name):
                with patch.object(np.linalg, method,
                                  side_effect=DecompositionReached("not executed")) as mocked:
                    for value in self.nonreal_inputs()+self.nonfinite_inputs():
                        if value is None and name in ("recover.rcond", "observable.rcond"):
                            continue
                        self.reject_quietly(lambda: operation(value))
                    mocked.assert_not_called()
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter("always")
                        with self.assertRaises(DecompositionReached):
                            operation(np.float64(.5))
                    self.assertEqual(caught, [])
                    mocked.assert_called_once()
                    if name in ("recover.rcond", "observable.rcond"):
                        mocked.reset_mock()
                        with self.assertRaises(DecompositionReached):
                            operation(None)
                        mocked.assert_called_once()
        with patch.object(np.linalg, "svd",
                          side_effect=DecompositionReached("not executed")) as mocked:
            for value in (1., np.float64(1.), 2., -.5):
                self.reject_quietly(lambda: mergeable.recover(self.summary(), rcond=value))
            mocked.assert_not_called()
            with self.assertRaises(DecompositionReached):
                mergeable.recover(self.summary(), rcond=0.)
            mocked.assert_called_once()

    def test_existing_standalone_module_imports_use_the_same_guard(self):
        directory = str(Path(__file__).resolve().parent)
        with patch.object(sys, "path", [directory, *sys.path]):
            for name in ("margin_readout", "summary_transport", "observable_readout"):
                module = importlib.import_module(name)
                self.assertEqual(Path(module.__file__).resolve().parent, Path(directory))
                guard = module._nonnegative if name == "observable_readout" else module._positive
                self.reject_quietly(lambda: guard(np.complex128(.5+2j), "control"))
                self.reject_quietly(lambda: guard(np.array(True), "control"))
                self.assertEqual(self.quiet(lambda: guard(Fraction(1, 2), "control")), .5)


if __name__ == "__main__":
    unittest.main()
