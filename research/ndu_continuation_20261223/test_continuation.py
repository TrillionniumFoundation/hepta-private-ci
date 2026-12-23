"""Behavioral checks for observable policy evaluation and charged execution."""
import unittest
import numpy as np
from fit_policy import (BASE, TEXT, IMAGE, FEE, fit_head, regression_design,
                        predict, root_targets, route_laws, root_choices)
from numpy_model import rollout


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
    def test_selected_path_uses_current_token_bank_after_resampling(self):
        shapes = {"encoder.0": (32, 128), "encoder.2": (16, 32),
                  "text_head": (10, 16), "image_head": (64, 16),
                  "text_refiner.0": (32, 90), "text_refiner.2": (10, 32),
                  "image_refiner.0": (32, 90), "image_refiner.2": (64, 32)}
        weights = {}
        for name, shape in shapes.items():
            weights[name + ".weight"] = np.zeros(shape, np.float32)
            weights[name + ".bias"] = np.zeros(shape[0], np.float32)
        policy = dict(width=100, margin=0)
        for name, outputs in (("root", 2), ("after_t", 1), ("after_i", 1)):
            policy[name] = dict(weight=np.zeros((10, 100, outputs)),
                                bias=np.full((10, outputs), -1.))
        policy["root"]["bias"][[1, 3], 0] = 1
        policy["root"]["bias"][[2, 6], 1] = 1
        policy["root"]["bias"][3, 1] = 1
        policy["after_t"]["bias"][4, 0] = 1
        policy["after_i"]["bias"][2, 0] = 1
        class Samples:
            def __init__(self, tokens):
                self.tokens = iter(tokens)
            def choice(self, count, p):
                return next(self.tokens)
        for tokens, route in (([0], ""), ([1, 4], "TI"), ([1, 5], "T"),
                              ([2, 8], "IT"), ([6], "I"), ([3, 5], "T")):
            actual = rollout(weights, np.zeros(128), policy, Samples(tokens))
            self.assertEqual(actual["route"], route)
            self.assertEqual(actual["macs"], BASE + 3200 * ("T" in route)
                             + 4928 * ("I" in route) + 200 + (100 if route else 0))

    def test_token_conditioning_represents_content_token_matching(self):
        features = np.zeros((20, 90))
        tokens = np.tile(np.arange(10), 2)
        features[:, 0] = np.repeat([-1., 1.], 10)
        features[np.arange(20), 16 + tokens] = 1
        target = np.where(tokens == 0, -features[:, 0],
                          np.where(tokens == 1, features[:, 0], 0))
        flat = fit_head(regression_design(features, np.ones(20)), target, 1e-8)
        conditioned = fit_head(regression_design(features, np.ones(20), True), target, 1e-8)
        self.assertGreater(np.mean((predict(flat, features)[:, 0] - target) ** 2), .19)
        np.testing.assert_allclose(predict(conditioned, features)[:, 0], target, atol=2e-8)
        self.assertEqual(conditioned["weight"].shape, (10, 90, 1))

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
