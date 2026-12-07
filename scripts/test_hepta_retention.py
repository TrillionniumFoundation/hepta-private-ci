"""Behavioral checks for shared-factor interference and isolated retention."""

import copy
import tempfile
from pathlib import Path
import unittest

import numpy as np

from hepta_cells.retention import (
    MacBudget,
    RetentionBank,
    UnknownTask,
    choose_candidate,
    fit_budget,
    training_mac,
)


class RetentionTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(71)
        self.x = rng.normal(size=(24, 3))
        self.panels = {
            "A": (self.x, self.x[:, :1]),
            "B": (self.x, self.x[:, 1:2]),
            "C": (self.x, self.x[:, 2:3]),
        }
        self.bank = RetentionBank(3, 1, tuple(self.panels), 9)

    def test_split_is_exact_function_preserving_and_isolates_old_tasks(self):
        fitted, _ = fit_budget(self.bank, self.panels, ("A",), MacBudget(100000))
        before = {t: fitted.head(t).predict(self.x) for t in self.panels}
        split = fitted.split("B")
        for task, prediction in before.items():
            np.testing.assert_array_equal(split.head(task).predict(self.x), prediction)
        after, _ = fit_budget(split, self.panels, ("B",), MacBudget(100000))
        for task in ("A", "C"):
            np.testing.assert_array_equal(
                after.head(task).predict(self.x), before[task]
            )
        self.assertLess(
            np.mean((after.head("B").predict(self.x) - self.panels["B"][1]) ** 2), 0.001
        )
        self.assertEqual(len(fitted.groups), 1)
        self.assertEqual(len(after.groups), 2)

    def test_existing_gradient_matches_independent_finite_difference(self):
        bank = copy.deepcopy(self.bank)
        bank.groups[0].second[:] = 0.3
        rate, epsilon = 0.01, 1e-6
        changed, _ = bank.step("A", *self.panels["A"], rate)
        numerical = np.zeros_like(bank.groups[0].first)
        for index in np.ndindex(numerical.shape):
            plus, minus = copy.deepcopy(bank), copy.deepcopy(bank)
            plus.groups[0].first[index] += epsilon
            minus.groups[0].first[index] -= epsilon
            losses = [
                np.mean((b.head("A").predict(self.x) - self.panels["A"][1]) ** 2)
                for b in (plus, minus)
            ]
            numerical[index] = (losses[0] - losses[1]) / (2 * epsilon)
        analytic = (bank.groups[0].first - changed.groups[0].first) / rate
        np.testing.assert_allclose(analytic, numerical, atol=1e-9, rtol=1e-7)

    def test_retention_gate_rejects_shared_drift_and_accepts_useful_split(self):
        parent, _ = fit_budget(self.bank, self.panels, ("A",), MacBudget(200000))
        shared, _ = fit_budget(parent, self.panels, ("B",), MacBudget(200000))
        split, _ = fit_budget(parent.split("B"), self.panels, ("B",), MacBudget(200000))
        chosen, gate = choose_candidate(
            parent,
            [("shared", shared), ("split", split)],
            {t: self.panels[t] for t in ("A", "B")},
            MacBudget(100000),
            current_task="B",
        )
        self.assertEqual(chosen.digest, split.digest)
        self.assertFalse(gate["candidates"][0]["retained"])
        self.assertTrue(gate["candidates"][1]["retained"])
        self.assertEqual(parent.parameters + 3, split.parameters)

    def test_budget_charges_actual_attempts_and_does_not_overrun(self):
        step_cost = training_mac(self.bank, "A", len(self.x))
        budget = MacBudget(3 * step_cost + step_cost // 2)
        _, receipt = fit_budget(self.bank, self.panels, ("A",), budget)
        self.assertEqual(receipt["steps"], 3)
        self.assertEqual(budget.used, 3 * step_cost)
        with self.assertRaises(ValueError):
            budget.charge("validation", step_cost)
        self.assertEqual(budget.used, 3 * step_cost)

    def test_checkpoint_restores_split_ownership_and_next_update(self):
        bank, _ = fit_budget(self.bank, self.panels, ("A",), MacBudget(20000))
        bank = bank.split("B")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "checkpoint"
            digest = bank.checkpoint(root, cursor=1, plan_sha256="a" * 64)
            restored, cursor = RetentionBank.restore(
                root, manifest_sha256=digest, plan_sha256="a" * 64
            )
            self.assertEqual((restored.digest, cursor), (bank.digest, 1))
            actual, _ = restored.step("B", *self.panels["B"], 0.05)
            expected, _ = bank.step("B", *self.panels["B"], 0.05)
            self.assertEqual(actual.digest, expected.digest)
            with self.assertRaises(FileExistsError):
                bank.checkpoint(root, cursor=1, plan_sha256="a" * 64)
            with self.assertRaises(ValueError):
                RetentionBank.restore(
                    root, manifest_sha256=digest, plan_sha256="b" * 64
                )

    def test_new_context_is_rejected_until_registered_without_changing_old_function(
        self,
    ):
        initial = RetentionBank(3, 1, ("A",), 9)
        trained, _ = fit_budget(initial, self.panels, ("A",), MacBudget(20000))
        with self.assertRaises(UnknownTask):
            trained.head("B")
        registered = trained.register_task("B", owner_task="A")
        np.testing.assert_array_equal(
            registered.head("A").predict(self.x), trained.head("A").predict(self.x)
        )
        np.testing.assert_array_equal(
            registered.head("B").predict(self.x), np.zeros((len(self.x), 1))
        )
        with self.assertRaises(UnknownTask):
            trained.head("B")
        self.assertEqual(registered.tasks, ("A", "B"))


if __name__ == "__main__":
    unittest.main()
