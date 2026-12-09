"""Independent solver comparison, observed-only prior and preserved old functions."""

from pathlib import Path
import tempfile
import unittest

import numpy as np

from hepta_cells.retention import MacBudget, RetentionBank
from hepta_cells.subspace_retention import fit_new_context, learned_prior
from hepta_cells.subspace_retention import least_squares, synthetic_curriculum


class SubspaceRetentionTests(unittest.TestCase):
    def test_declared_ridge_matches_svd_on_rank_deficient_primal_and_dual(self):
        for x in (
            np.array([[1.0, 2.0], [2.0, 4.0], [3.0, 6.0]]),
            np.array([[1.0, 2.0, 3.0], [2.0, 4.0, 6.0]]),
        ):
            y = np.arange(1.0, len(x) + 1).reshape(-1, 1)
            ridge = 0.125
            u, singular, vt = np.linalg.svd(x, full_matrices=False)
            expected = vt.T @ (
                (singular / (singular**2 + len(x) * ridge))[:, None] * (u.T @ y)
            )
            result, rec = least_squares(x, y, MacBudget(100000), ridge=ridge)
            np.testing.assert_allclose(result, expected, rtol=1e-12, atol=1e-13)
            self.assertEqual(rec["regularization"]["diagonal_additions"], min(x.shape))
            self.assertEqual(rec["regularization"]["diagonal_shift"], len(x) * ridge)
            self.assertEqual(
                rec["kind"], "dual_ridge" if x.shape[0] < x.shape[1] else "primal_ridge"
            )

    def test_invalid_strength_fails_before_spending_dense_budget(self):
        x = np.eye(2)
        for bad in (True, -0.3, float("nan"), float("inf"), 10**500, 1.6e308):
            budget = MacBudget(100)
            with self.assertRaises(ValueError):
                least_squares(x, x[:, :1], budget, ridge=bad)
            self.assertEqual(budget.used, 0)

    def test_explicit_solver_matches_independent_svd_for_primal_and_dual(self):
        rng = np.random.default_rng(873)
        for rows, width in ((32, 8), (8, 32)):
            x, y = rng.normal(size=(rows, width)), rng.normal(size=(rows, 1))
            budget = MacBudget(1000000)
            weights, receipt = least_squares(x, y, budget)
            reference = np.linalg.lstsq(x, y, rcond=None)[0]
            np.testing.assert_allclose(weights, reference, rtol=1e-11, atol=1e-12)
            self.assertGreater(budget.used, 0)
            self.assertGreater(receipt["solve"]["scalar_arithmetic"], 0)

    def test_learned_prior_is_observed_and_confirmation_is_not_generated_by_default(
        self,
    ):
        data, truth = synthetic_curriculum(
            11, "mixed", width=16, old_rows=32, new_rows=8
        )
        self.assertTrue(all(role != "confirmation" for _, role in data))
        training = {
            t: (data[t, "train"]["features"], data[t, "train"]["targets"])
            for t in ("A0", "A1")
        }
        bank, receipt = learned_prior(training, 11, MacBudget(1000000))
        basis = bank.groups[0].first[0]
        np.testing.assert_allclose(basis.T @ basis, np.eye(2), atol=1e-12)
        self.assertGreater(
            np.linalg.norm(
                basis @ basis.T - truth["true_basis"] @ truth["true_basis"].T
            ),
            1e-6,
        )
        self.assertIn("TRAIN observations only", receipt["source"])

    def test_shared_and_private_candidates_preserve_old_functions_and_restore(self):
        data, _ = synthetic_curriculum(23, "mixed", width=16, old_rows=32, new_rows=8)
        training = {
            t: (data[t, "train"]["features"], data[t, "train"]["targets"])
            for t in ("A0", "A1")
        }
        bank, _ = learned_prior(training, 23, MacBudget(1000000))
        old = {
            t: bank.head(t).predict(data[t, "development"]["features"])
            for t in bank.tasks
        }
        for mode in ("shared", "private"):
            source = data["B", "train"]
            fitted, _ = fit_new_context(
                bank,
                "B",
                source["features"],
                source["targets"],
                MacBudget(1000000),
                organization=mode,
            )
            for task in bank.tasks:
                np.testing.assert_array_equal(
                    old[task],
                    fitted.head(task).predict(data[task, "development"]["features"]),
                )
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary) / "model"
                pin = fitted.checkpoint(root, cursor=2, plan_sha256="4" * 64)
                restored, cursor = RetentionBank.restore(
                    root, manifest_sha256=pin, plan_sha256="4" * 64
                )
                self.assertEqual(cursor, 2)
                self.assertEqual(fitted.digest, restored.digest)


if __name__ == "__main__":
    unittest.main()
