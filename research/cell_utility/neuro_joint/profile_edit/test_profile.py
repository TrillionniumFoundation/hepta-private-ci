"""Exact candidate moments, repeat compression, derivative checks, and work-accounting tests."""
from hashlib import sha256
import json
import unittest

import numpy as np

from ..amplitude import optimizer as opt
from .groups import Groups
from . import study, train


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(5823)
        n, d = 45, 6
        x = self.rng.integers(0, 2, (n, d)).astype(float)
        lag = self.rng.integers(0, 2, (n, d)).astype(float)
        ema = self.rng.integers(0, 8, (n, d))/8.
        state = self.rng.integers(0, 8, (n, d))/8.
        state[:, 1] = x[:, 1]
        for value in (x, lag, ema, state):
            value[10:18] = value[:8]
        self.batch = opt.Inputs(x, lag, ema, state)
        self.y = self.rng.choice((-1., 1.), n)
        self.theta = self.rng.normal(size=(d, 5))

    def test_reference(self):
        info = study.group_audit(self.batch, self.y)
        self.assertEqual(info["empty"], 1)
        self.assertLess(info["groups"], info["active_rows"])
        self.assertLess(info["gradient_gap"], 1e-10)

    def test_empty_signal(self):
        self.batch.state = self.batch.x
        groups = Groups(self.batch, self.y)
        self.assertEqual(len(groups.features), 0)
        np.testing.assert_array_equal(groups.transform(self.theta)[0], opt.augment(self.batch.x))
        result = train.train(self.batch, self.y, "refine")
        self.assertEqual(result.report["work"]["column_candidates"], 0)

    def test_cannot_round_to_force_a_match(self):
        self.batch.x[0, 0] = 1.
        self.batch.state[0, 0] = .2
        with self.assertRaises(ArithmeticError):
            Groups(self.batch, self.y)

    def test_fresh_changes_against_exact_schur(self):
        groups = Groups(self.batch, self.y)
        z = groups.transform(self.theta)[0]
        proposals = self.theta[0]+train.menu(True)
        selected = groups.buckets[0]
        values = selected.evaluate(proposals)
        prior = selected.gather @ z
        for j in range(2):
            if j:
                z[:, 2] = self.rng.random(len(z))
            gram = z.T @ z+4*np.eye(z.shape[1])
            b = z.T @ self.y
            context = selected.gather @ z
            moments = selected.moments(context, values, gram, b, 0)
            score = train.reward(gram, b, 0, *moments)
            columns = np.tile(z[:, [0]], (1, len(proposals)))
            columns[selected.rows] = values[selected.lookup]
            target = opt.schur(z, gram, b, self.y, 0, columns)[0]
            np.testing.assert_allclose(score, target, atol=1e-10, rtol=1e-10)
            if j:
                wrong = selected.moments(prior, values, gram, b, 0)
                self.assertGreater(np.max(np.abs(wrong[0]-moments[0])), 1e-3)

    def test_reduced_costs(self):
        raw = train.train(self.batch, self.y, "raw_tie")
        group = train.train(self.batch, self.y, "pooled_tie")
        self.assertTrue(study.equivalence(raw, group)["passed"])
        self.assertLess(group.report["work"]["sigmoids"], raw.report["work"]["sigmoids"])
        self.assertEqual(group.report["work"]["backward"], 0)
        for name in ("pooled_bp", "pooled_head"):
            fit = train.train(self.batch, self.y, name)
            self.assertAlmostEqual(opt.objective(self.batch, self.y, fit.gate, fit.w), fit.report["loss"], places=8)
            self.assertEqual(fit.report["work"]["full_forward"], fit.report["work"]["backward"]+1)

    def test_evidence(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("recording required")
        data = json.loads(path.read_bytes())
        for k, digest in data["sources"].items():
            self.assertEqual(sha256((study.HERE/k).read_bytes()).hexdigest(), digest)
        training = data["training"]
        self.assertEqual(training["groups"]["groups"], 9000)
        self.assertEqual(training["old"], train.OLD)
        self.assertEqual(set(training["measures"]), set(train.METHODS))
        self.assertLess(training["maintenance"]["max_delete_difference"], 1e-7)
        for p in data["panels"].values():
            self.assertEqual(p["tasks"], 114)
            self.assertEqual(p["rust"]["changed"], 0)
            self.assertEqual(p["tie_flips"], 0)
        for method, record in training["measures"].items():
            self.assertEqual(len(record["trials"]), 3)
            if method in study.BPS:
                self.assertGreater(record["work"]["backward"], 0)
            else:
                self.assertEqual(record["work"]["backward"], 0)
        self.assertEqual(data["passed"], training["speed"]["old"]["faster"]
                         and all(p["quality_met"] for p in data["panels"].values()))
