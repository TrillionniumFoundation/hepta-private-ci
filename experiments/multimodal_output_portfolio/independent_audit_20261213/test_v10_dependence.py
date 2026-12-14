"""Non-data tests for the pinned V10 adapter; real replay is a separate gate."""

import inspect
import unittest

import numpy as np

import run_v10_dependence as run
from export_v10_scenarios import choose_from_cache


def menu_arrays():
    widths = np.array([0, 4, 960, 100, 600])
    paths = np.array([(a, b) for a in range(5) for b in range(5)
                      if (a or b == 0) and widths[a] + widths[b] <= 1060])
    first, last = paths.T
    increment = (first > 0) * (54 * 32 + 56 * 5) + 32 * (widths[first] + widths[last])
    pairs = np.indices((17, 17)).reshape(2, -1).T
    group = 5 * first[pairs[:, 0]] + first[pairs[:, 1]]
    total = 2 * 59552 + increment[pairs].sum(1)
    return first, last, increment, pairs, group, total


class FrozenAdapterTests(unittest.TestCase):
    def test_same_mac_and_scoring_isolation(self):
        first, last, increment, pairs, groups, total = menu_arrays()
        rng = np.random.default_rng(20261213)
        for _ in range(12):
            forecast = rng.normal(size=(2, 8, 17))
            early = rng.normal(size=(2, 17))
            late = rng.normal(size=(4, 2, 4, 5))
            labels, menus, independent, pure, weights, reserved, report = run.plan_groups(
                forecast, pairs, groups, total)
            routes = run.continue_groups(menus, early, late, first, last, 59552 + increment, reserved)
            self.assertLessEqual(reserved, 160000)
            np.testing.assert_array_equal((59552 + increment[routes]).sum(1), reserved)
            self.assertAlmostEqual(weights.sum(), 1.)
            self.assertTrue(report["robust_mixed"]["certificate_pass"])
            before = routes.copy()
            a = run.score_selected(rng.uniform(size=(2, 17)), routes, increment)
            b = run.score_selected(rng.uniform(size=(2, 17)), routes, increment)
            np.testing.assert_array_equal(routes, before)
            self.assertFalse(np.allclose(a, b))
            self.assertEqual(labels[independent], groups[np.flatnonzero(
                (pairs == routes[independent]).all(1))[0]])
            self.assertIn(labels[pure], labels)

    def test_chooser_reads_only_selected_mask_and_first_action(self):
        first, last, _, pairs, groups, _ = menu_arrays()
        rng = np.random.default_rng(412513)
        early = rng.normal(size=(2, 17))
        for label in np.unique(groups):
            menu = pairs[groups == label]
            initial = first[menu[0]]
            late = rng.normal(size=(4, 2, 4, 5))
            expected = choose_from_cache(early, late, initial, menu, last)
            alternate = rng.normal(size=late.shape) * 1e6
            mask = int(initial[0] != 0) + 2 * int(initial[1] != 0)
            for request in np.flatnonzero(initial):
                alternate[mask, request, initial[request] - 1] = late[mask, request, initial[request] - 1]
            got = choose_from_cache(early, alternate, initial, menu, last)
            np.testing.assert_array_equal(got, expected)

    def test_decision_signatures_exclude_terminal_truth(self):
        for function in (run.plan_groups, run.continue_groups, choose_from_cache):
            self.assertNotIn("terminal_loss", inspect.signature(function).parameters)

    def test_mixture_averages_exp_moments_before_log(self):
        terminal = np.array([[.1, 1.], [.4, .7]])
        chosen = np.array([[0, 0], [1, 1]])
        weights = np.array([.25, .75])
        score = run.score_selected(terminal, chosen, np.zeros(2))[:, 0]
        expected = (weights[:, None] * np.exp(1.5 * terminal[:, chosen[:, 0]].T)).sum() / 2
        self.assertAlmostEqual(float(weights @ score), float(expected))
        self.assertNotAlmostEqual(float(np.log(weights @ score)), float(weights @ np.log(score)))


if __name__ == "__main__":
    unittest.main()
