from fractions import Fraction
import unittest
from unittest.mock import patch

import numpy as np
from scipy import sparse

from ... import algebra
from ...factor import triangular as t
from .. import bound, low
from . import guard, route


class CertifiedDirection(unittest.TestCase):
    def setUp(self):
        self.x = np.array([[7., .221], [.217, 4.], [1.14, .51]])
        self.y = np.eye(2)[[0, 1, 0]]
        self.q = np.array([[.1, .42], [2., 1.15], [.42, .1]])
        gram, rhs = algebra.moments(self.x, self.y, 1.)
        self.budget = guard.Budget.initial(gram, rhs)
        self.gram = gram-self.x[:1].T @ self.x[:1]
        self.rhs = rhs-self.x[:1].T @ self.y[:1]
        self.low = low.initialize(self.x[1:].astype(np.float32), self.y[1:].astype(np.float32))

    def exact(self):
        a, b = map(Fraction, self.x[1])
        c, d = map(Fraction, self.x[2])
        r, s, t = 1+a*a+c*c, a*b+c*d, 1+b*b+d*d
        det = r*t-s*s
        weights = [[(t*u-s*v)/det, (r*v-s*u)/det] for u, v in ((c, d), (a, b))]
        return [[sum(Fraction(f)*coef for f, coef in zip(q, w, strict=True))
                 for w in weights] for q in self.q]

    def check_scores(self, predictions, radii):
        expected = self.exact()
        for i, row in enumerate(expected):
            for k, value in enumerate(row):
                self.assertLess(abs(Fraction(float(predictions[i, k]))-value), Fraction(radii[i]))

    def test_corrupted_direction_still_has_a_posteriori_bound(self):
        # Hold a stale readout on purpose. Even a poor direction can be checked.
        stale = t.Head(self.low.r, self.low.w+np.float32(.1))
        check = guard.refine(stale, self.gram, self.rhs, self.budget)
        for factor in (self.low.r, self.low.r*np.float32(1.8)):
            corrected, radii, state = guard.correct(self.gram, factor, check, self.q.T)
            self.check_scores(corrected, radii)
            again, other, _ = guard.correct(self.gram, factor, check, self.q.T, state)
            self.check_scores(again, other)

    def test_feature_envelopes_cover_packed_and_unpacked_scores(self):
        z = sparse.csr_matrix(self.q)
        check = guard.refine(self.low, self.gram, self.rhs, self.budget)
        for deployed in (self.low.w, low.decode(*low.quantize(self.low.w))):
            radii = guard.fast_radius(z, bound.Rows.prepare(z), check.audit, deployed)
            self.check_scores(z.astype(np.float32) @ deployed, radii)
            scalar = bound.threshold(bound.Rows.prepare(z), check.audit, deployed)*.5
            self.assertTrue(np.all(radii <= scalar+1e-14))

    def test_exact_tie_never_forces_full_solve_or_action(self):
        x = np.array([[1., 0.], [1., 0.]])
        y = np.eye(2)
        gram, rhs = algebra.moments(x, y, 1.)
        state = low.initialize(x.astype(np.float32), y.astype(np.float32))
        z = sparse.csr_matrix(x)
        times = dict(audit=0., endpoint=0., rescore=0., last=0.)
        with patch.object(route.t, "solve", side_effect=AssertionError("unexpected full solve")):
            out = route.score_batch(state, gram, rhs, guard.Budget.initial(gram, rhs),
                                    z, z.astype(np.float32), bound.Rows.prepare(z), False, times)
        self.assertEqual(list(out.attempts), ["endpoint", "rescore", "direction", "second"])
        self.assertEqual(out.action.tolist(), [-1, -1])

    def test_unusable_moments_and_duplicate_decisions_fail(self):
        with self.assertRaises(ValueError):
            guard.Budget.initial(-self.gram, self.rhs)
        with self.assertRaises(ValueError):
            guard.Budget.initial(self.gram.astype(np.float32), self.rhs)
        out = route.Output.empty(1, 2)
        ids = np.array([0])
        scores = np.array([[1., 2.]])
        pending = out.consider("endpoint", ids, scores, np.array([.5]))
        self.assertTrue(pending[0])
        out.consider("rescore", ids, scores, np.array([.49]))
        self.assertEqual(out.action[0], 1)
        with self.assertRaises(ValueError):
            out.consider("direction", ids, scores, np.zeros(1))
