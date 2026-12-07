"""Independent normal-equation and fold-isolation checks on numerical fixtures."""

import unittest

import numpy as np

from hepta_cells.retention import MacBudget
from hepta_cells.software_ridge import fit_dual_ridge, select_train_groups


class SoftwareRidgeTests(unittest.TestCase):
    def test_folded_raw_head_satisfies_primal_equations(self):
        rng = np.random.default_rng(991)
        x = rng.normal(size=(12, 7)) * np.arange(1, 8) + np.arange(7)
        y = (x[:, :1] > 0).astype(float)
        budget = MacBudget(1000000)
        fitted, receipt = fit_dual_ridge(x, y, "standardize_train_only", 0.01, budget)
        z = (x - fitted["mean_x"]) / fitted["scale"]
        yc = y - fitted["mean_y"]
        normal_error = (
            z.T @ z + receipt["effective_lambda"] * np.eye(x.shape[1])
        ) @ fitted["normalized_weight"] - z.T @ yc
        np.testing.assert_allclose(normal_error, 0, atol=1e-10, rtol=0)
        np.testing.assert_allclose(
            x @ fitted["weight"] + fitted["bias"],
            z @ fitted["normalized_weight"] + fitted["mean_y"],
            atol=1e-12,
            rtol=0,
        )
        self.assertEqual(budget.used, receipt["dense_mac"])
        self.assertGreater(receipt["solver"]["dense_mac"], 0)

    def test_held_out_values_do_not_change_their_fold_fit(self):
        rng = np.random.default_rng(631)
        x = rng.normal(size=(12, 5))
        y = (x[:, :1] > 0).astype(float)
        groups = np.array([f"source-{i // 3}" for i in range(12)])
        reference = dict(
            normalizations=["standardize_train_only"], relative_lambdas=[0.01]
        )
        _, first = select_train_groups(x, y, groups, reference, MacBudget(1000000))
        changed = x.copy()
        changed[:3] += 10000
        _, second = select_train_groups(
            changed, y, groups, reference, MacBudget(1000000)
        )
        a = first["candidates"][0]["folds"][0]
        b = second["candidates"][0]["folds"][0]
        self.assertEqual(a["held_out_train_group"], "source-0")
        self.assertEqual(a["fit"]["fitted_sha256"], b["fit"]["fitted_sha256"])
        self.assertNotEqual(a["metrics"]["predictions"], b["metrics"]["predictions"])


if __name__ == "__main__":
    unittest.main()
