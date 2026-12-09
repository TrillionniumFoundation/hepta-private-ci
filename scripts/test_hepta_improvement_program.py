"""Verify effective updates, isolation and outcome-dependent allocation."""

import unittest

import numpy as np

from hepta_cells.improvement_program import Program, apply_program, mutations, panel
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

    def test_ridge_survives_serialization_mutation_and_changes_real_proposals(self):
        initial, train, dev = self.data(0.8)
        legacy = Program()
        self.assertEqual(
            legacy.digest,
            "47b13e9834402a4fda7768f57c727365817b9a3b1930cc0ffa24d19163e37c73",
        )
        self.assertNotIn("ridge", legacy.specification())
        self.assertEqual(Program(ridge=0).digest, legacy.digest)
        changed = Program(ridge=0.2)
        self.assertEqual(Program(**changed.specification()).digest, changed.digest)
        self.assertNotEqual(changed.digest, legacy.digest)
        self.assertTrue(all(p.ridge == 0.2 for p in mutations(changed, 1)))
        old_identity = initial.digest
        args = (
            initial,
            (train["B"]["features"], train["B"]["targets"]),
            (dev["B"]["features"], dev["B"]["targets"]),
        )
        _, before, old = apply_program(
            *args, legacy, MacBudget(1000000), parameter_price=0.0
        )
        _, after, new = apply_program(
            *args, changed, MacBudget(1000000), parameter_price=0.0
        )
        self.assertEqual(old["dense_mac_used"], new["dense_mac_used"])
        self.assertEqual(new["program_digest"], changed.digest)
        self.assertEqual(new["program"]["ridge"], 0.2)
        self.assertEqual(initial.digest, old_identity)
        for (name, base), (updated, candidate), fit in zip(
            before, after, new["fits"], strict=True
        ):
            self.assertEqual(name, updated)
            self.assertEqual(fit["solve"]["regularization"]["per_observation"], 0.2)
            self.assertNotEqual(base.head("B").digest, candidate.head("B").digest)
            for task in initial.tasks:
                self.assertEqual(candidate.head(task).digest, initial.head(task).digest)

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
