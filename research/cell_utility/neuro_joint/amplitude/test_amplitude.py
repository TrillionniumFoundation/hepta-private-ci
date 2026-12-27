"""Normal equations, conditional Schur gains, matched BP gradients, and frozen evidence."""
from hashlib import sha256
import json
import unittest

import numpy as np

from . import optimizer as model
from . import signals
from . import study


class AmplitudeTest(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(123)
        self.batch = model.Inputs(*(self.rng.random((49, 4)) for _ in range(4)))
        self.y = self.rng.choice((-1., 1.), 49)

    def test_mask_equivalence_and_resets(self):
        x = np.eye(64, dtype=int)
        episodes = [dict(features=x[:2]), dict(features=x[1:3])]
        views = signals.simple(episodes)
        self.assertFalse(views["lag"][[0, 2]].any())
        np.testing.assert_array_equal(views["lag"][1], x[0]*signals.Q)
        np.testing.assert_array_equal(views["ema"][1], (x[0]+2*x[1])*(signals.Q//4))
        np.testing.assert_array_equal(views["ema"][2], x[1]*signals.Q//2)

    def test_tied_score_and_positive_label(self):
        reply = np.array([[2.], [0.], [-1.]])
        hit = study.correct(reply, np.array([1, 1, 0]), np.array([1., 0.]))
        np.testing.assert_array_equal(hit, np.array([True, False, True]))

    def test_per_column_schur_gain(self):
        _, z, _, _ = model.origin(self.batch, self.y)
        gram = z.T @ z+model.RIDGE*np.eye(z.shape[1])
        j = 2
        new = self.rng.random((len(z), 7))
        gains, _, _, _ = model.schur(z, gram, z.T @ self.y, self.y, j, new)
        _, stripped = model.fixed(np.delete(z, j, axis=1), self.y)
        for index in range(new.shape[1]):
            z[:, j] = new[:, index]
            _, fresh = model.fixed(z, self.y)
            self.assertAlmostEqual(gains[index], stripped-fresh, places=10)

    def test_no_bp_hidden_edit(self):
        fit = model.direct(self.batch, self.y)
        self.assertTrue(np.max(np.diff([a for a, _ in fit.curve])) < 1e-8)
        self.assertAlmostEqual(fit.curve[-1][0], model.objective(self.batch, self.y,
                                                                fit.gate, fit.weights), places=9)
        z = model.augment(self.batch.transform(fit.gate)[0])
        np.testing.assert_allclose(fit.weights, model.ridge(z, self.y), atol=1e-12)

    def test_gradients_both_ways(self):
        for reduced in (False, True):
            p = self.rng.normal(size=(20 if reduced else 25))*0.3
            def fn(v):
                return model.backprop(self.batch, self.y, v, reduced)
            _, grad, _ = fn(p)
            for j in range(len(p)):
                offset = np.zeros_like(p)
                offset[j] = 1e-5
                fd = (fn(p+offset)[0]-fn(p-offset)[0])/2e-5
                self.assertAlmostEqual(grad[j], fd, places=6)
            fit = model.bp(self.batch, self.y, reduced)
            self.assertLessEqual(fit.curve[-1][0], fit.curve[0][0])

    def test_integer_merge(self):
        tick = np.rint(self.batch.x*signals.Q).astype(np.int32)
        w = model.ridge(model.augment(tick/signals.Q), self.y)
        info = model.verify_integer(tick, self.y, [10, 10, 20, 9], w)
        self.assertTrue(info["exact_reversal"])

    def test_grouping(self):
        names = [signals.MAIN, signals.MAIN+"_mask", "raw", "lag", "ema", "trace", "home", "learned", "ring_home"]
        names += [mode+"-"+arm for mode in signals.STATES for arm in (*model.METHODS, *study.LINEAR)]
        labels = np.tile([0, 1], 5)
        ids = np.repeat([1, 2], [8, 2])
        table = {name: np.arange(10) < 8 for name in names}
        figure = study.comparisons(labels, ids, table)
        scores = figure["scores"]["raw"]
        self.assertEqual((scores["hit"], scores["balanced"], scores["macro"]), (.8, .8, .5))
        self.assertFalse(figure["amplitude_pass"])

    def test_changes_of_hidden_gate_need_more_than_first_and_second_moments(self):
        # Three admissible five-tick exponential averages, with current and lag both zero.
        def result(triplet):
            state = np.asarray(triplet, float)[:, None]/32
            zero = np.zeros_like(state)
            data = model.Inputs(zero, zero, state, state)
            basis = data.wide(False)
            h, _ = data.transform(np.array([[0., 0., 0., 2., 0.]]))
            z = model.augment(h)
            return basis.T @ basis, z.T @ z
        left, left_new = result([0,3,3])
        right, right_new = result([1,1,4])
        np.testing.assert_array_equal(left, right)
        self.assertGreater(np.max(np.abs(left_new-right_new)), 2e-4)

    def test_real(self):
        path = signals.HERE/"results.json"
        if not path.exists():
            self.skipTest("requires original archives")
        result = json.loads(path.read_bytes())
        for f, digest in result["sources"].items():
            self.assertEqual(sha256((signals.HERE/f).read_bytes()).hexdigest(), digest)
        train = result["training"]
        self.assertEqual(train["train_tasks"], 103)
        self.assertEqual(sum(train["spans"]), 7725)
        self.assertEqual(train["train_inputs"]["truncated"], 4014)
        self.assertEqual(set(train["gates"]), set(signals.STATES))
        for mode in train["gates"].values():
            self.assertEqual(mode["expand"]["parameters"], 385)
            self.assertEqual(mode["direct"]["evaluated"], 1920)
            for method in model.METHODS:
                self.assertLessEqual(mode[method]["loss"], mode["initial"]+1e-8)
        for panel in result["panels"].values():
            self.assertTrue(panel["inputs"]["future_invariant"])
            self.assertEqual(len(panel["native"]), 3)
            self.assertTrue(all(r["n"] == panel["n"] for r in panel["native"].values()))
        p = result["primary"]
        self.assertEqual(p["substitution"], p["bp_quality"] and p["bp_objective"] and p["bp_time"])
