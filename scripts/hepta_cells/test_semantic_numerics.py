"""Independent numerical oracles and real immutable head-training regressions."""

from decimal import Decimal, localcontext
import json
import unittest

import numpy as np

from .component_types import digest
from .semantic import (
    CallableFeatureBackend,
    LocalHead,
    LocalObjective,
    SemanticBinding,
    SemanticCell,
    SemanticTrainingError,
    SharedSemanticPool,
)
from .semantic_component import SemanticComponent, semantic_bundle


def decimal_cross_entropy(logits, targets):
    """Direct scalar probabilities, independently evaluated beyond float64 precision."""
    with localcontext() as context:
        context.prec = 800
        losses, gradients = [], []
        for row, label in zip(logits, targets):
            values = [Decimal.from_float(float(value)) for value in row]
            exponentials = [value.exp() for value in values]
            total = sum(exponentials)
            losses.append(total.ln() - values[int(label)])
            gradients.append(
                [
                    (value / total - int(index == label)) / len(targets)
                    for index, value in enumerate(exponentials)
                ]
            )
        return float(sum(losses) / len(targets)), np.asarray(gradients, dtype=float)


class SemanticNumericsTests(unittest.TestCase):
    def assert_matches_oracle(self, logits, targets):
        logits = np.asarray(logits, dtype=float)
        targets = np.asarray(targets, dtype=int)
        objective = LocalObjective("cross_entropy", logits.shape[1], "class")
        actual = objective.loss_and_gradient(logits, targets)
        expected = decimal_cross_entropy(logits, targets)
        np.testing.assert_allclose(actual[0], expected[0], rtol=3e-14, atol=0)
        np.testing.assert_allclose(actual[1], expected[1], rtol=3e-14, atol=0)
        return actual

    def test_confident_correct_class_preserves_representable_tails(self):
        for margin in (40.0, 80.0, 700.0):
            with self.subTest(margin=margin):
                loss, gradient = self.assert_matches_oracle([[margin, 0.0]], [0])
                self.assertGreater(loss, 0)
                self.assertLess(gradient[0, 0], 0)
                self.assertEqual(gradient[0, 0], -gradient[0, 1])

    def test_multiclass_ties_wrong_labels_and_single_class_match_oracle(self):
        for row, label in (
            ([40.0, 0.0, -2.0], 0),
            ([0.0, 40.0, 0.0], 1),
            ([40.0, 40.0, 0.0], 0),
            ([40.0, 0.0], 1),
            ([5.0], 0),
        ):
            with self.subTest(logits=row, label=label):
                self.assert_matches_oracle([row], [label])

    def test_batch_mean_and_common_logit_shift_preserve_objective(self):
        logits = np.asarray([[40.0, 0.0, -2.0], [1.0, -1.0, 2.0], [-1.0, 3.0, 3.0]])
        labels = np.asarray([0, 2, 1])
        loss, gradient = self.assert_matches_oracle(logits, labels)
        shifted_loss, shifted_gradient = self.assert_matches_oracle(
            logits + 1024, labels
        )
        self.assertEqual(loss, shifted_loss)
        np.testing.assert_array_equal(gradient, shifted_gradient)
        np.testing.assert_allclose(gradient.sum(axis=1), 0, atol=1e-16, rtol=0)

    def test_gradient_matches_finite_differences_away_from_saturation(self):
        logits = np.asarray([[0.3, -0.7, 2.1], [-1.0, 0.2, 1.4]])
        labels = np.asarray([2, 1])
        objective = LocalObjective("cross_entropy", 3, "class")
        _, gradient = objective.loss_and_gradient(logits, labels)
        numerical = np.empty_like(logits)
        epsilon = 1e-6
        for index in np.ndindex(logits.shape):
            plus, minus = logits.copy(), logits.copy()
            plus[index] += epsilon
            minus[index] -= epsilon
            numerical[index] = (
                objective.loss_and_gradient(plus, labels)[0]
                - objective.loss_and_gradient(minus, labels)[0]
            ) / (2 * epsilon)
        np.testing.assert_allclose(gradient, numerical, rtol=2e-7, atol=1e-9)

    def exercise_tail_proposal(self, *, low_rank):
        binding = SemanticBinding(*(digest(f"tail:{index}") for index in range(5)))
        calls = []

        def encode(inputs):
            calls.append(len(inputs))
            return np.asarray(inputs, dtype=float)

        pool = SharedSemanticPool()
        pool.register_backend(
            CallableFeatureBackend(binding, 1, encode, lambda: binding.base)
        )
        head = (
            LocalHead(np.ones((1, 1)), np.asarray([40.0, 0.0]), np.zeros((1, 2)))
            if low_rank
            else LocalHead(np.zeros((1, 2)), np.asarray([40.0, 0.0]))
        )
        cell = SemanticCell(
            "mem", binding, head, LocalObjective("cross_entropy", 2, "class")
        )
        source = SemanticComponent(pool, cell, semantic_bundle(cell, "artifact:source"))
        before = (
            source.identity,
            source.bundle.record(),
            tuple(a.tobytes() for a in head.arrays),
        )
        proposed, candidate = source.propose(
            [np.asarray([1.0])],
            np.asarray([0]),
            artifact_id="artifact:tail-candidate",
            evaluation_profile=digest("tail:evaluation"),
            learning_rate=1.0,
        )
        loss, gradient = decimal_cross_entropy([[40.0, 0.0]], [0])
        trained = candidate.head.second if low_rank else candidate.head.first
        np.testing.assert_allclose(trained, -gradient, rtol=3e-14, atol=0)
        self.assertGreater(trained[0, 0], 0)
        if low_rank:
            np.testing.assert_array_equal(candidate.head.first, head.first)
        np.testing.assert_allclose(candidate.loss_before, loss, rtol=3e-14, atol=0)
        self.assertEqual(candidate.training_receipt["completed_steps"], 1)
        self.assertEqual(candidate.training_receipt["status"], "completed")
        self.assertEqual(calls, [1])
        self.assertEqual(
            (
                source.identity,
                source.bundle.record(),
                tuple(a.tobytes() for a in head.arrays),
            ),
            before,
        )
        self.assertNotEqual(proposed.identity, source.identity)
        self.assertEqual(
            candidate.training_receipt["source_bundle_digest"], source.bundle.digest()
        )
        for array in head.arrays + candidate.head.arrays:
            self.assertFalse(array.flags.writeable)
            with self.assertRaises(ValueError):
                array.setflags(write=True)

    def test_dense_proposal_preserves_tail_update_and_source_immutability(self):
        self.exercise_tail_proposal(low_rank=False)

    def test_low_rank_proposal_preserves_tail_update_and_source_immutability(self):
        self.exercise_tail_proposal(low_rank=True)

    def test_mse_local_head_update_remains_unchanged(self):
        binding = SemanticBinding(*(digest(f"mse:{index}") for index in range(5)))
        pool = SharedSemanticPool()
        pool.register_backend(
            CallableFeatureBackend(
                binding, 1, lambda inputs: np.asarray(inputs), lambda: binding.base
            )
        )
        cell = SemanticCell(
            "mem",
            binding,
            LocalHead.initialize(1, 1),
            LocalObjective("mse", 1, "value"),
        )
        candidate = pool.train_candidate(
            cell, [np.asarray([2.0])], [[3.0]], learning_rate=0.1
        )
        np.testing.assert_allclose(candidate.head.first, [[1.2]], rtol=1e-15)
        np.testing.assert_allclose(candidate.head.bias, [0.6], rtol=1e-15)
        self.assertEqual(candidate.loss_before, 9.0)
        self.assertLess(candidate.loss_after, 1e-28)
        np.testing.assert_array_equal(cell.head.first, [[0.0]])

    def test_mse_mean_preserves_representable_large_result(self):
        objective = LocalObjective("mse", 1, "value")
        logits = np.asarray([[1.5e154], [0.0]])
        with localcontext() as context:
            context.prec = 800
            expected = float(Decimal.from_float(logits[0, 0]) ** 2 / 2)
        with np.errstate(over="raise", invalid="raise"):
            loss, gradient = objective.loss_and_gradient(logits, np.zeros((2, 1)))
        self.assertTrue(np.isfinite(loss))
        np.testing.assert_allclose(loss, expected, rtol=2e-15, atol=0)
        np.testing.assert_array_equal(gradient, logits)

    def test_cross_entropy_mean_preserves_representable_large_result(self):
        objective = LocalObjective("cross_entropy", 2, "class")
        with np.errstate(over="raise", invalid="raise"):
            loss, gradient = objective.loss_and_gradient(
                np.asarray([[0.0, -1e308], [0.0, -1e308]]), np.asarray([1, 1])
            )
            shifted_loss, shifted_gradient = objective.loss_and_gradient(
                np.asarray([[1e308, 1e308]]), np.asarray([0])
            )
        self.assertEqual(loss, 1e308)
        np.testing.assert_array_equal(gradient, [[0.5, -0.5], [0.5, -0.5]])
        self.assertEqual(shifted_loss, float(np.log(2)))
        np.testing.assert_array_equal(shifted_gradient, [[-0.5, 0.5]])

    def test_loss_rejects_nonfinite_values_and_unrepresentable_ranges(self):
        for kind, logits, targets in (
            ("mse", [[1e160]], [[0.0]]),
            ("mse", [[1e308]], [[-1e308]]),
            ("mse", [[1.0]], [[float("inf")]]),
            ("mse", [[float("nan")]], [[0.0]]),
            ("cross_entropy", [[1e308, -1e308]], [1]),
            ("cross_entropy", [[float("inf"), 0.0]], [0]),
        ):
            with self.subTest(kind=kind, logits=logits, targets=targets):
                objective = LocalObjective(kind, len(logits[0]), "range")
                with self.assertRaises(ValueError):
                    with np.errstate(over="raise", invalid="raise"):
                        objective.loss_and_gradient(
                            np.asarray(logits), np.asarray(targets)
                        )

    def test_initial_loss_failure_retains_serializable_attempt(self):
        binding = SemanticBinding(*(digest(f"range:{index}") for index in range(5)))
        pool = SharedSemanticPool()
        pool.register_backend(
            CallableFeatureBackend(
                binding, 1, lambda inputs: np.asarray(inputs), lambda: binding.base
            )
        )
        cell = SemanticCell(
            "mem",
            binding,
            LocalHead([[1e160]], [0.0]),
            LocalObjective("mse", 1, "value"),
        )
        before = cell.digest
        with self.assertRaises(SemanticTrainingError) as raised:
            pool.train_candidate(cell, [np.asarray([1.0])], [[0.0]], learning_rate=0.25)
        receipt = raised.exception.receipt
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["completed_steps"], 0)
        self.assertEqual(receipt["source_digest"], before)
        self.assertGreaterEqual(receipt["host_wall_seconds"], 0)
        json.dumps(receipt, allow_nan=False)
        self.assertEqual(cell.digest, before)
        self.assertEqual(cell.used_items, 1)

    def test_large_finite_training_receipt_is_serializable(self):
        binding = SemanticBinding(*(digest(f"finite:{index}") for index in range(5)))
        pool = SharedSemanticPool()
        pool.register_backend(
            CallableFeatureBackend(
                binding, 1, lambda inputs: np.asarray(inputs), lambda: binding.base
            )
        )
        cell = SemanticCell(
            "mem",
            binding,
            LocalHead([[1e154]], [0.0]),
            LocalObjective("mse", 1, "value"),
        )
        before = cell.digest
        candidate = pool.train_candidate(
            cell, [np.asarray([1.0])], [[0.0]], learning_rate=0.25
        )
        self.assertTrue(np.isfinite(candidate.loss_before))
        self.assertEqual(candidate.loss_after, 0.0)
        self.assertEqual(candidate.training_receipt["status"], "completed")
        self.assertEqual(candidate.training_receipt["completed_steps"], 1)
        json.dumps(candidate.training_receipt, allow_nan=False)
        self.assertEqual(cell.digest, before)


if __name__ == "__main__":
    unittest.main()
