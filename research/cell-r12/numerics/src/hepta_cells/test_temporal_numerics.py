"""Independent numerical checks for partially observed temporal class targets."""

from decimal import Decimal, localcontext
import unittest

import numpy as np

from hepta_pred1.models import KINDS, Model, coarsened_nll_and_gradient

from .cfc import CfCModel
from .temporal import TemporalConfig, TemporalKernel


def decimal_coarsened_loss(logits, allowed, sample_weights=None):
    """Direct event probabilities and derivatives, evaluated at 800 digits."""
    with localcontext() as context:
        context.prec = 800
        weights = [
            Decimal.from_float(float(value))
            for value in (
                np.ones(len(logits)) if sample_weights is None else sample_weights
            )
        ]
        weights = [value / sum(weights) for value in weights]
        losses, gradients = [], []
        for row, mask, weight in zip(logits, allowed, weights):
            exponentials = [Decimal.from_float(float(value)).exp() for value in row]
            total = sum(exponentials)
            selected = sum(value for value, keep in zip(exponentials, mask) if keep)
            losses.append(weight * (total / selected).ln())
            gradients.append(
                [
                    weight * (value / total - (value / selected if keep else 0))
                    for value, keep in zip(exponentials, mask)
                ]
            )
        return float(sum(losses)), np.asarray(gradients, dtype=float)


def constant_model(kind, logits):
    factory = CfCModel if kind == "cfc" else Model
    model = factory(kind, 2, 1, len(logits), 2, 0)
    for value in model.params.values():
        value.fill(0)
    model.params["by"][:] = logits
    return model


class TemporalNumericsTests(unittest.TestCase):
    def assert_model_matches_oracle(self, kind, logits, allowed, weights=None):
        logits, allowed = np.asarray(logits, float), np.asarray(allowed, bool)
        model = constant_model(kind, logits)
        actual_loss, gradients = model.loss_and_grads(
            np.zeros((len(allowed), 2, 2)),
            np.zeros((len(allowed), 1)),
            allowed,
            sample_weights=weights,
        )
        expected_loss, expected_gradient = decimal_coarsened_loss(
            np.repeat(logits[None], len(allowed), axis=0), allowed, weights
        )
        np.testing.assert_allclose(actual_loss, expected_loss, rtol=3e-14, atol=0)
        np.testing.assert_allclose(
            gradients["by"], expected_gradient.sum(axis=0), rtol=3e-14, atol=0
        )
        return actual_loss, gradients

    def test_confident_allowed_event_retains_loss_and_both_gradient_tails(self):
        # Original failure: [40, 0], allowed=[True, False] gave loss=0 and
        # bias gradient=[0, exp(-40)], violating common-logit shift invariance.
        for kind in (*KINDS, "cfc"):
            for margin in (40.0, 80.0, 700.0):
                with self.subTest(kind=kind, margin=margin):
                    loss, gradients = self.assert_model_matches_oracle(
                        kind, [margin, 0.0], [[True, False]]
                    )
                    self.assertGreater(loss, 0)
                    self.assertLess(gradients["by"][0], 0)
                    self.assertEqual(gradients["by"][0], -gradients["by"][1])

    def test_partial_labels_ties_wrong_events_and_single_class_match_oracle(self):
        cases = (
            ([40.0, 39.0, 0.0], [[True, True, False]]),
            ([0.0, 40.0, -2.0], [[True, False, True]]),
            ([40.0, 40.0, 0.0], [[True, False, False]]),
            ([0.0, 40.0, 39.0], [[True, False, False]]),
            ([5.0], [[True]]),
        )
        for kind in (*KINDS, "cfc"):
            for logits, allowed in cases:
                with self.subTest(kind=kind, logits=logits, allowed=allowed):
                    self.assert_model_matches_oracle(kind, logits, allowed)

    def test_common_logit_shift_preserves_loss_and_every_parameter_gradient(self):
        for kind in (*KINDS, "cfc"):
            with self.subTest(kind=kind):
                original = self.assert_model_matches_oracle(
                    kind, [40.0, 39.0, 0.0], [[True, True, False]]
                )
                shifted = self.assert_model_matches_oracle(
                    kind, [1064.0, 1063.0, 1024.0], [[True, True, False]]
                )
                self.assertEqual(original[0], shifted[0])
                for key in original[1]:
                    np.testing.assert_array_equal(original[1][key], shifted[1][key])
                gradient = original[1]["by"]
                self.assertLessEqual(
                    abs(gradient.sum()), np.max(abs(gradient)) * 1e-15
                )

    def test_weighted_partial_labels_and_zero_weight_row_match_oracle(self):
        for kind in (*KINDS, "cfc"):
            with self.subTest(kind=kind):
                self.assert_model_matches_oracle(
                    kind,
                    [2.0, 0.0, -1.0],
                    [[True, False, True], [False, True, False], [True, True, True]],
                    [0.0, 2.0, 3.0],
                )

    def test_finite_weight_rescaling_preserves_the_weighted_objective(self):
        logits = np.asarray([[2.0, 0.0], [0.0, 3.0], [-1.0, 1.0]])
        allowed = np.asarray([[True, False], [True, False], [True, True]])
        weights = np.asarray([1.0, 2.0, 3.0])
        expected = decimal_coarsened_loss(logits, allowed, weights)
        for scale in (1.0, 1e-308, 4e307):
            with self.subTest(scale=scale), np.errstate(all="raise"):
                actual = coarsened_nll_and_gradient(logits, allowed, weights * scale)
                np.testing.assert_allclose(actual[0], expected[0], rtol=3e-14, atol=0)
                np.testing.assert_allclose(actual[1], expected[1], rtol=3e-14, atol=0)

    def test_unrepresentable_logit_range_is_rejected_without_nonfinite_output(self):
        for allowed in ([[True, False]], [[False, True]], [[True, True]]):
            with self.subTest(allowed=allowed), np.errstate(all="raise"):
                with self.assertRaisesRegex(ValueError, "logit range"):
                    coarsened_nll_and_gradient([[1e308, -1e308]], allowed)
        # A large common offset is harmless when its differences are finite.
        loss, gradient = coarsened_nll_and_gradient(
            [[1e308, 1e308]], [[True, False]]
        )
        self.assertEqual(loss, float(np.log(2.0)))
        np.testing.assert_array_equal(gradient, [[-0.5, 0.5]])

    def test_all_allowed_retains_zero_information_and_optimizer_state(self):
        for kind in (*KINDS, "cfc"):
            with self.subTest(kind=kind):
                model = constant_model(kind, [40.0, 0.0])
                x, action = np.zeros((1, 2, 2)), np.zeros((1, 1))
                model.fit_step(x, action, [[False, True]])
                before = {
                    group: {
                        key: value.copy()
                        for key, value in getattr(model, group).items()
                    }
                    for group in ("params", "m", "v")
                }
                steps = model.steps
                loss, gradients = model.loss_and_grads(x, action, [[True, True]])
                self.assertEqual(loss, 0.0)
                self.assertTrue(
                    all(np.count_nonzero(value) == 0 for value in gradients.values())
                )
                model.fit_step(x, action, [[True, True]])
                self.assertEqual(model.steps, steps)
                for group, arrays in before.items():
                    for key, value in arrays.items():
                        np.testing.assert_array_equal(
                            getattr(model, group)[key], value
                        )

    def test_real_temporal_proposal_keeps_parent_and_updates_both_tail_logits(self):
        for kind in ("gru", "diag_ssm", "cfc"):
            with self.subTest(kind=kind):
                kernel = TemporalKernel("pred", TemporalConfig(2, 1, 2, 2, kind=kind))
                for value in kernel._model.params.values():
                    value.fill(0)
                kernel._model.params["by"][:] = [40.0, 0.0]
                source = kernel.weights_sha256, kernel.optimizer_sha256
                candidate, receipt = kernel.train_candidate(
                    np.zeros((1, 2, 2)),
                    np.zeros((1, 1)),
                    np.asarray([[True, False]]),
                )
                self.assertEqual(
                    source, (kernel.weights_sha256, kernel.optimizer_sha256)
                )
                self.assertEqual(receipt["validated_updates"], 1)
                self.assertGreater(receipt["losses"][0], 0)
                self.assertGreater(candidate._model.params["by"][0], 40)
                self.assertLess(candidate._model.params["by"][1], 0)


if __name__ == "__main__":
    unittest.main()
