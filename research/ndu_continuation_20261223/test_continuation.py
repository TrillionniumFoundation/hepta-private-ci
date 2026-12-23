"""Behavioral checks for observable policy evaluation and charged execution."""
import unittest
import numpy as np
from fit_policy import (BASE, TEXT, IMAGE, FEE, fit_head, regression_design,
                        predict, root_targets, route_laws, root_choices)


def fixture(width=90):
    p0 = np.full((2, 10), 0.1)
    trans = np.broadcast_to(np.eye(10), (2, 10, 10)).copy()
    tree = dict(p0=p0, p_t=trans, p_it=trans,
                features_root=np.zeros((2, 10, width)),
                features_after_t=np.zeros((2, 10, 10, width)),
                features_after_i=np.zeros((2, 10, width)))
    rewards = dict(q0=np.zeros((2, 10)), q_i=np.ones((2, 10)),
                   q_ti=np.ones((2, 10, 10)), q_it=np.ones((2, 10, 10)))
    policy = dict(width=width, margin=0,
        root=dict(weight=np.zeros((width, 2)), bias=np.array([-1., -1.])),
        after_t=dict(weight=np.zeros((width, 1)), bias=np.array([-1.])),
        after_i=dict(weight=np.zeros((width, 1)), bias=np.array([-1.])))
    return tree, rewards, policy


class ContinuationTests(unittest.TestCase):
    def test_root_target_uses_frozen_child_not_hidden_max(self):
        tree, rewards, policy = fixture()
        targets = root_targets(policy, tree, rewards)
        np.testing.assert_allclose(targets[..., 0], -FEE * (TEXT + 90))
        # A hindsight oracle would add the positive image opportunity; the
        # deployed child rejects it, so it must be absent from the root target.
        self.assertGreater(1 - FEE * IMAGE, 0.9)
        policy["after_t"]["bias"][:] = 1
        changed = root_targets(policy, tree, rewards)
        np.testing.assert_allclose(changed[..., 0] - targets[..., 0], 1 - FEE * IMAGE)

    def test_every_route_charges_root_and_only_reached_child(self):
        for width in (90, 100):
            for route, expected in (("", BASE + 2 * width),
                ("T", BASE + TEXT + 3 * width),
                ("I", BASE + IMAGE + 3 * width),
                ("TI", BASE + TEXT + IMAGE + 3 * width),
                ("IT", BASE + TEXT + IMAGE + 3 * width)):
                tree, _, policy = fixture(width)
                if route:
                    policy["root"]["bias"][0 if route[0] == "T" else 1] = 1
                if len(route) == 2:
                    policy["after_t" if route[0] == "T" else "after_i"]["bias"][:] = 1
                laws = route_laws(tree, policy=policy)
                active = {r for r, (p, c) in laws.items() if p.sum() > 0}
                self.assertEqual(active, {route})
                self.assertEqual(laws[route][1], expected)
                self.assertLessEqual(expected, 18000)
                self.assertAlmostEqual(sum(p.sum() for p, c in laws.values()), 2)

    def test_margin_and_ties_have_same_stopping_semantics(self):
        tree, _, policy = fixture()
        policy["margin"] = .02
        policy["root"]["bias"][:] = .02
        np.testing.assert_array_equal(root_choices(policy, tree), 0)
        policy["root"]["bias"][:] = .03
        np.testing.assert_array_equal(root_choices(policy, tree), 1)

    def test_folding_standardization_preserves_weighted_solution(self):
        rng = np.random.default_rng(4187)
        x = rng.normal(size=(80, 4)) * np.array([1, 10, .1, 4]) + 3
        w = rng.random(80)
        y = x @ np.array([.1, -.2, 3., .4]) + 7
        design = regression_design(x, w)
        head = fit_head(design, y, 1e-8)
        np.testing.assert_allclose(predict(head, x)[:, 0], y, atol=3e-7)
        self.assertLess(head["normal_equation_residual"], 1e-12)


if __name__ == "__main__":
    unittest.main()
