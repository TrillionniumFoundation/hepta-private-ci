"""Verify effective updates, isolation and outcome-dependent allocation."""

import unittest

import numpy as np

from hepta_cells.improvement_program import Program, apply_program, panel
from hepta_cells.retention import MacBudget
from hepta_cells.subspace_retention import learned_prior


class ImprovementProgramTests(unittest.TestCase):
    def data(self, residual):
        kwargs = dict(
            width=20,
            old_rows=32,
            new_rows=16,
            development_rows=128,
            fitness_rows=32,
            noise=0.0,
            partition="unit",
        )
        train = panel(123, "gaussian", residual, "train", **kwargs)
        dev = panel(123, "gaussian", residual, "development", **kwargs)
        initial, _ = learned_prior(
            {t: (train[t]["features"], train[t]["targets"]) for t in ("A0", "A1")},
            123,
            MacBudget(1000000),
        )
        return initial, train, dev

    def test_shortcut_reads_no_development_and_retains_old_functions(self):
        initial, train, dev = self.data(0.0)
        before = initial.digest
        result, proposals, record = apply_program(
            initial,
            (train["B"]["features"], train["B"]["targets"]),
            None,
            Program(residual_threshold=0.01),
            MacBudget(1000000),
            parameter_price=0.0,
        )
        self.assertTrue(record["shared_shortcut"])
        self.assertEqual(len(proposals), 1)
        self.assertEqual(record["dense_mac"]["validation"], 0)
        self.assertEqual(initial.digest, before)
        for task in initial.tasks:
            np.testing.assert_array_equal(
                initial.head(task).predict(dev[task]["features"]),
                result.head(task).predict(dev[task]["features"]),
            )

    def test_private_update_scale_changes_actual_function_and_costs_are_paid(self):
        initial, train, dev = self.data(1.0)
        arguments = (
            (train["B"]["features"], train["B"]["targets"]),
            (dev["B"]["features"], dev["B"]["targets"]),
        )
        private, receipts = [], []
        for scale in (1.0, 0.75):
            _, proposals, receipt = apply_program(
                initial,
                *arguments,
                Program(private_scale=scale),
                MacBudget(1000000),
                parameter_price=0.0,
            )
            private.append(dict(proposals)["private"])
            receipts.append(receipt)
        np.testing.assert_allclose(
            private[1].head("B").predict(arguments[1][0]),
            0.75 * private[0].head("B").predict(arguments[1][0]),
            atol=1e-14,
        )
        self.assertEqual(receipts[0]["dense_mac"], receipts[1]["dense_mac"])
        self.assertGreater(receipts[0]["dense_mac"]["validation"], 0)
        self.assertEqual(receipts[0]["scalar_multiplies_outside_dense_mac"], 20)
        self.assertIsNone(receipts[0]["train_residual_mse"])
        self.assertEqual(len(receipts[0]["fits"]), 2)
        with self.assertRaisesRegex(ValueError, "budget exhausted"):
            apply_program(
                initial, *arguments, Program(), MacBudget(1), parameter_price=0.0
            )


if __name__ == "__main__":
    unittest.main()
