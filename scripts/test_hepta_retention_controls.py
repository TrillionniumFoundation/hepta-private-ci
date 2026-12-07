"""Controls must receive the same task and never read confirmation labels."""

import copy
import unittest

import numpy as np

from hepta_cells.retention import MacBudget, fit_budget
from hepta_cells.retention_controls import Monolith, Retrieval, TASKS, panel


class ControlsTests(unittest.TestCase):
    def test_strong_monolith_retains_old_tasks_while_fitting_conflicting_laws(self):
        model = Monolith(12)
        known, previous = {}, None
        for task in TASKS:
            data = panel(19, "conflict", task, "train", rows=64)
            known[task] = data["features"], data["targets"]
            before = model.head("A").predict(known["A"][0]).copy()
            model, _ = fit_budget(model, known, (task,), MacBudget(300000))
            if previous is not None:
                np.testing.assert_array_equal(
                    model.head("A").predict(known["A"][0]), before
                )
            previous = model.digest
        for task in TASKS:
            fresh = panel(19, "conflict", task, "confirmation", rows=64)
            self.assertLess(
                np.mean(
                    (model.head(task).predict(fresh["features"]) - fresh["targets"])
                    ** 2
                ),
                1e-6,
            )

    def test_source_domains_and_retained_lookup_are_explicit(self):
        train = panel(19, "shared", "A", "train", rows=24)
        fresh = panel(19, "shared", "A", "confirmation", rows=24)
        self.assertFalse(set(train["keys"]) & set(fresh["keys"]))
        for method in ("exact_kv", "bm25", "nearest_record"):
            lookup = Retrieval(method)
            lookup.admit(train)
            predicted, covered = lookup.predict(train)
            np.testing.assert_array_equal(predicted, train["targets"])
            self.assertTrue(covered.all())
            changed = copy.deepcopy(fresh)
            changed["targets"] *= -100
            first, mask = lookup.predict(fresh)
            second, same_mask = lookup.predict(changed)
            np.testing.assert_array_equal(first, second)
            np.testing.assert_array_equal(mask, same_mask)
            self.assertEqual(bool(mask.any()), method != "exact_kv")


if __name__ == "__main__":
    unittest.main()
