from fractions import Fraction
import shutil
import unittest

import numpy as np
from scipy import sparse

from .. import algebra
from ..factor import triangular as t
from . import bound as b, low, study


class FinitePrecision(unittest.TestCase):
    def test_score_enclosure_against_exact_two_by_two_rational(self):
        # Two tiny rows remain after removing the row with largest leverage.
        x = np.array([[7.1, 3.3], [.0043, .0069], [.0058, .0092]])
        y = np.eye(2)[[0, 0, 1]]
        query = np.array([[.3082, .8126], [1., 2.]])
        gram, rhs = algebra.moments(x, y, 1.)
        study.cache_remove(gram, rhs, x[:1], y[:1])
        state = t.solve(gram, rhs)
        anchor = b.audit(gram, rhs, state.w)
        a, c = map(Fraction, x[1])
        d, e = map(Fraction, x[2])
        g, h, j = 1+a*a+d*d, a*c+d*e, 1+c*c+e*e
        determinant = g*j-h*h
        w = [[(j*s-h*u)/determinant, (-h*s+g*u)/determinant] for s, u in ((a, c), (d, e))]
        for column in range(2):
            errors = [Fraction(state.w[row, column])-w[column][row] for row in range(2)]
            self.assertLess(sum(v*v for v in errors), Fraction(anchor.radius)**2)
        z = sparse.csr_matrix(query)
        for model in (state.w, state.w.astype(np.float32),
                      low.decode(*low.quantize(state.w.astype(np.float32)))):
            radii = b.threshold(b.Rows.prepare(z), anchor, model)/2.
            actual = z.astype(model.dtype) @ model
            for i, row in enumerate(query):
                for output, coeff in enumerate(w):
                    expected = sum(Fraction(value)*weight for value, weight in zip(row, coeff, strict=True))
                    self.assertLess(abs(Fraction(float(actual[i, output]))-expected), Fraction(radii[i]))

    def test_quantization_can_flip_action_and_margin_routes_it(self):
        x, y = np.array([[.0001, 1.], [.001, 1.]]), np.eye(2)
        z = sparse.csr_matrix([[1., 0.]])
        gram, rhs = algebra.moments(x, y, 1.)
        state = t.solve(gram, rhs)
        packed = low.decode(*low.quantize(state.w.astype(np.float32)))
        ref = b.score(z, state.w)[0]
        anchor = b.audit(gram, rhs, state.w)
        report, _ = study.route(z, z.astype(np.float32), b.Rows.prepare(z), packed,
                                anchor, anchor, gram, rhs, ref, None, ref)
        self.assertEqual(report["blind"]["different"], 1)
        self.assertEqual(report["checked"]["served"], 0)
        self.assertEqual(report["retry"]["served"], 1)
        self.assertEqual(report["retry"]["different"], 0)
        self.assertEqual(report["abstain"], 0)

    def test_tie_survives_rebuild_and_is_declined(self):
        gram, rhs = np.eye(2), np.zeros((2, 2))
        anchor = b.audit(gram, rhs, rhs)
        z = sparse.csr_matrix([[1., 1.]])
        truth = np.zeros(1, dtype=int)
        report, _ = study.route(z, z.astype(np.float32), b.Rows.prepare(z), rhs.astype(np.float32),
                                anchor, anchor, gram, rhs, truth, None, truth)
        self.assertEqual(report["direct"]["rows"], 1)
        self.assertEqual(report["abstain"], 1)
        passed, _ = study.gate(truth, np.ones(1), np.ones(1), truth)
        self.assertFalse(passed[0])

    def test_zero_columns_and_invalid_geometry(self):
        w = np.array([[0., 1.], [0., -.5]], dtype=np.float32)
        codes, scale = low.quantize(w)
        self.assertEqual(codes.dtype, np.int8)
        np.testing.assert_array_equal(low.decode(codes, scale)[:, 0], 0.)
        with self.assertRaises(ValueError):
            low.quantize(w.astype(float))
        with self.assertRaises(ValueError):
            low.decode(codes, -scale)
        for wrong in (np.array([[-1., 1.]]), np.array([[0., 10.]]), np.array([[0., np.nan]])):
            x = sparse.csr_matrix(wrong)
            with self.assertRaises(ValueError):
                b.check_input(x, np.array([[1., 0.]]), x)
        with self.assertRaises(ValueError):
            b.audit(np.eye(2, dtype=np.float32), np.eye(2), np.eye(2))

    @unittest.skipUnless(shutil.which("cc"), "requires a C compiler")
    def test_float32_continuous_state(self):
        rng = np.random.default_rng(6)
        x, y = rng.random((128, 9)), np.eye(6)[np.arange(128) % 6]
        z = sparse.csr_matrix(rng.random((20, 9)))
        b.check_input(sparse.csr_matrix(x), y, z)
        state = low.initialize(sparse.csr_matrix(x.astype(np.float32)), y.astype(np.float32))
        gram, rhs = algebra.moments(x, y, 1.)
        with low.kernel() as fn:
            with self.assertRaises(ValueError):
                low.remove(fn, state, x[:1], y[:1])
            with self.assertRaises(np.linalg.LinAlgError):
                low.remove(fn, state, x[:1].astype(np.float32)*np.float32(1000.),
                           y[:1].astype(np.float32))
            for i in range(32):
                u, v = x[i:i+1], y[i:i+1]
                state = low.remove(fn, state, u.astype(np.float32), v.astype(np.float32))
                study.cache_remove(gram, rhs, u, v)
                low.float32(state.r, state.w)
                audit = b.audit(gram, rhs, state.w)
                improved = b.audit(gram, rhs, low.refine(state, audit.residual))
                reference = t.solve(*algebra.moments(x[i+1:], y[i+1:], 1.))
                for test in (audit, improved):
                    self.assertLess(np.linalg.norm(test.weights-reference.w, axis=0).max(), test.radius)
                self.assertLess(np.max(np.abs(improved.weights-reference.w)), 1e-8)
