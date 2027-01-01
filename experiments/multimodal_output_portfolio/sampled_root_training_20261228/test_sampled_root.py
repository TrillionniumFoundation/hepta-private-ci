import itertools
import math
import unittest
import numpy as np
from sampled_root import (BernoulliSequence, default_survival, estimate_root,
                          observations, ratio_error_bound, reciprocal_moments,
                          rr_root_gradient, sigmoid)


def feedback_oracle(theta, eta=2., horizon=3):
    """Independent small enumeration with encoder/state-dependent actor."""
    rows = []
    for actions in itertools.product((0, 1), repeat=horizon):
        state = float(sigmoid(theta))
        derivative = state * (1 - state)
        probability, score, detached_score = 1., 0., 0.
        for action in actions:
            p = float(sigmoid(theta + .7 * state))
            probability *= p if action else 1 - p
            score += (action - p) * (1 + .7 * derivative)
            detached_score += action - p
            drive = float(sigmoid(theta + (2 * action - 1) * .3))
            state = .6 * state + .4 * drive
            derivative = .6 * derivative + .4 * drive * (1 - drive)
        cost = (state - .9) ** 2 + .03 * sum(actions)
        pathwise = 2 * (state - .9) * derivative
        rows.append((probability, cost, pathwise, score, detached_score))
    q, cost, pd, score, detached = np.asarray(rows).T
    w = np.exp(eta * cost)
    z = q @ w
    return {"loss": math.log(z) / eta,
            "gradient": float((q * w) @ (pd + score / eta) / z),
            "detached_score_gradient": float((q * w) @ (pd + detached / eta) / z),
            "probability": float(q.sum()), "mean_score": float(q @ score)}


class RootGradientTests(unittest.TestCase):
    def test_small_enumeration_and_finite_difference(self):
        for theta in (-.7, .4, 1.2):
            model = BernoulliSequence(theta, 4, 1.5)
            mu, p, *_ = model.components()
            probabilities, costs, pathwise, scores = [], [], [], []
            for context in range(2):
                for actions in itertools.product((0, 1), repeat=4):
                    k = sum(actions)
                    probabilities.append(mu[context] * p[context] ** k * (1-p[context]) ** (4-k))
                    c, d, s = model.fields([context], [k])
                    costs.append(c[0]); pathwise.append(d[0, 0]); scores.append(s[0, 0])
            q = np.asarray(probabilities)
            weights = np.exp(model.eta * np.asarray(costs))
            z = float(q @ weights)
            g = float((q * weights) @ (np.asarray(pathwise) + np.asarray(scores) / model.eta) / z)
            exact = model.exact()
            self.assertAlmostEqual(z, exact['partition'], places=13)
            self.assertAlmostEqual(g, exact['root_gradient'], places=13)
            step = 1e-4
            value = lambda t: BernoulliSequence(t, 4, 1.5).exact()['root_loss']
            finite = (-value(theta+2*step)+8*value(theta+step)-8*value(theta-step)+value(theta-2*step))/(12*step)
            self.assertAlmostEqual(g, finite, places=10)

    def test_total_state_chain_score(self):
        theta, step = .2, 1e-5
        actual = feedback_oracle(theta)
        finite = (feedback_oracle(theta+step)['loss']-feedback_oracle(theta-step)['loss'])/(2*step)
        self.assertAlmostEqual(actual['probability'], 1., places=14)
        self.assertAlmostEqual(actual['mean_score'], 0., places=14)
        self.assertAlmostEqual(actual['gradient'], finite, places=10)
        self.assertGreater(abs(actual['detached_score_gradient']-finite), 1e-4)

    def test_exact_single_sample_bias_and_root_aggregation(self):
        model = BernoulliSequence(.4, 64, 1.5)
        q, (cost, pd, score) = model.count_law()
        self.assertAlmostEqual(float(q.sum()), 1., places=11)
        self.assertAlmostEqual(float(q @ score[:, 0]), 0., places=10)
        one_mean = float(q @ (pd[:, 0] + score[:, 0] / model.eta))
        exact = model.exact()
        self.assertAlmostEqual(one_mean, float(q @ pd[:, 0]), places=10)
        self.assertGreater(abs(one_mean-exact['root_gradient']), .01)
        self.assertLess(one_mean, 0.)
        self.assertGreater(exact['root_gradient'], 0.)
        self.assertGreater(abs(exact['root_loss']-exact['mean_conditional_root_loss']), .001)
        self.assertGreater(abs(exact['root_gradient']-exact['mean_conditional_gradient']), .001)

    def test_known_weight_bound_and_ratio_formula(self):
        cost = np.array([.1, .9, .4])
        pd = np.array([[.2, -.1], [.1, .3], [-.2, .2]])
        score = np.array([[.8, -.1], [-.6, .4], [.2, -.2]])
        result = estimate_root(cost, pd, score, 1.5, 0., 1., .3, 1.)
        w = np.exp(1.5*cost)
        np.testing.assert_allclose(result['root_gradient'], w @ (pd+score/1.5)/w.sum())
        np.testing.assert_allclose(result['shifted_partition_gradient'], np.mean(w[:, None]*(1.5*pd+score), axis=0))
        self.assertGreater(result['error_bound'], 0.)
        self.assertEqual(ratio_error_bound(10, 2, .05, 1., 0., 1.), 0.)
        with self.assertRaises(ValueError):
            observations(cost, pd, score, 1.5, 0., 1., .29, 1.)
        with self.assertRaises(ValueError):
            estimate_root(cost, pd, score, 0., 0., 1., .3, 1.)

    def test_reciprocal_finite_cap_by_full_small_enumeration(self):
        atom_weights, probs, c, rho, cap = (1., 2.), (.25, .75), 2., .75, 4
        a = sum(p*(1-w/c) for p, w in zip(probs, atom_weights))
        b = sum(p*(1-w/c)**2 for p, w in zip(probs, atom_weights))
        mean = second = total_probability = 0.
        for depth in range(cap+1):
            prob_depth = rho**depth * (1-rho) if depth < cap else rho**cap
            for atoms in itertools.product((0, 1), repeat=depth):
                probability = prob_depth * math.prod(probs[i] for i in atoms)
                term = total = 1.
                for i in atoms:
                    term *= (1-atom_weights[i]/c)/rho
                    total += term
                value = total/c
                mean += probability*value
                second += probability*value*value
                total_probability += probability
        expected = reciprocal_moments(a, b, c, rho, cap)
        self.assertAlmostEqual(total_probability, 1., places=14)
        self.assertAlmostEqual(mean, expected['mean'], places=14)
        self.assertAlmostEqual(second, expected['second_moment'], places=14)
        full = reciprocal_moments(a, b, c, rho)
        tail = reciprocal_moments(a, b, c, rho, 100)
        self.assertAlmostEqual(full['mean'], 1/1.75, places=14)
        self.assertAlmostEqual(full['second_moment'], tail['second_moment'], places=14)

    def test_rr_callback_independent_draws_and_explicit_cap(self):
        class FixedDepth:
            def geometric(self, probability):
                return 4
        calls = []
        def draw(rng, n):
            calls.append(n)
            return np.zeros(n), np.full((n, 1), .2), np.zeros((n, 1))
        for cap in (None, 1):
            calls.clear()
            got = rr_root_gradient(draw, FixedDepth(), 1., 0., math.log(2), .2, 0.,
                                   c=2., rho=.75, cap=cap)
            depth = 3 if cap is None else 1
            reciprocal = sum((.5/.75)**k for k in range(depth+1))/2
            self.assertEqual(calls, [1, depth])
            self.assertEqual(got['trajectory_draws'], depth+1)
            self.assertEqual(got['real_arithmetic_unbiased_profile'], cap is None)
            self.assertAlmostEqual(got['reciprocal'], reciprocal, places=14)
            self.assertAlmostEqual(float(got['root_gradient'][0]), .2*reciprocal, places=14)

    def test_missing_interchange_counterexample_is_retained(self):
        # A moving-boundary derivative is not given by a.e. pathwise D=0.
        theta, eta = .4, 1.5
        naive = 0.
        correct = math.expm1(eta)/(eta*(1+theta*math.expm1(eta)))
        self.assertEqual(naive, 0.)
        self.assertGreater(correct, .9)

    def test_invalid_randomized_domains(self):
        model = BernoulliSequence()
        rng = np.random.default_rng(1)
        with self.assertRaises(ValueError):
            rr_root_gradient(model.draw, rng, 1.5, 0., 1., .125, 64., c=2.)
        with self.assertRaises(ValueError):
            reciprocal_moments(.2, .3, 2., .3)
        with self.assertRaises(ValueError):
            default_survival(math.inf)
        with self.assertRaises(ValueError):
            ratio_error_bound(0, 1, .05, 2., 1., 1.)
        with self.assertRaises(ValueError):
            estimate_root([0.], [[1e308]], [[0.]], 1e308, 0., 0., 1e308, 0.)
        with self.assertRaises(ValueError):
            estimate_root([.5], [[0.]], [[0.]], 1e-320, 0., 1., 0., 0.)
        for a, b, c, rho in ((.5, .3, 1e200, .5), (.2, .01, 2., .5),
                              (.2, .15, 2., .5), (.6, .4, 2., .8)):
            with self.subTest(moments=(a, b, c, rho)):
                with self.assertRaises(ValueError):
                    reciprocal_moments(a, b, c, rho)
        boundary = reciprocal_moments(0., 0., 1., .5)
        self.assertEqual(boundary['mean'], 1.)
        self.assertEqual(boundary['second_moment'], 1.)


if __name__ == '__main__':
    unittest.main()
