import unittest
from fractions import Fraction
from unittest.mock import patch

import numpy as np
from scipy import sparse

from corpus import CAP, Turn, components, features, tokens
from student import (K, LAM, choose, decode, gradients, linked, macro, predict,
                     rewire, ridge, spherical)


class Check(unittest.TestCase):
    def test_transitive_groups(self):
        t = tokens
        self.assertEqual(components([[t("Cat")], [t("Blue"), t("CA T")],
                                     [t("CAT!"), t("blue")], [t("")]]), [0, 0, 0, 3])

    def test_label_blind_inputs(self):
        words = tokens("look up parcel")
        a = Turn(0, 0, words, ("a",))
        b = Turn(99, 4, words, None)
        x = features([a, b])
        np.testing.assert_array_equal(x[0].toarray(), x[1].toarray())
        with self.assertRaises(ValueError):
            macro([b], [()])

    def test_equal_group_weight(self):
        turns = [Turn(0, i, (), ()) for i in range(10)] + [Turn(1, 10, (), ("x",))]
        self.assertEqual(macro(turns, [()]*11), Fraction(1, 2))

    def test_bp_gradient(self):
        rng = np.random.default_rng(9)
        x = sparse.csr_matrix(rng.normal(size=(5, 4)))
        y = np.eye(3)[[1, 0, 2, 2, 1]]
        net = [rng.normal(size=s) for s in [(4, 2), (2,), (2, 3), (3,)]]
        directions = [rng.normal(size=p.shape) for p in net]
        _, grad = gradients(x, y, net)
        expected = sum((d*g).sum() for d, g in zip(directions, grad, strict=True))

        def at(t):
            return gradients(x, y, [p+t*d for p, d in zip(net, directions, strict=True)])[0]

        self.assertAlmostEqual((at(1e-6)-at(-1e-6))/2e-6, expected, places=7)

    def test_ridge_duplicate_rank(self):
        x = np.array([[1, 3, 3], [1, 3, 3], [2, -1, -1]], dtype=float)
        y = np.eye(3)
        w = ridge(sparse.csr_matrix(x), y)
        np.testing.assert_allclose(w, np.linalg.solve(x.T@x + LAM*np.eye(3), x.T@y),
                                   rtol=1e-11, atol=1e-12)

    def test_degree_only(self):
        graph = [0, 0, 1, 3, 4, 2, 6, 0]
        sampled = rewire(graph)
        self.assertEqual([j == p for j, p in enumerate(sampled)],
                         [j == p for j, p in enumerate(graph)])

    def test_link_scores(self):
        rng = np.random.default_rng(123)
        x = sparse.csr_matrix(rng.normal(size=(3, 5)))
        bank = rng.normal(size=(3, 5, 4))
        got = linked(x, np.array([1, 2, 4]), np.array([0, 2, 1, 2, 0]), [0, 0, 1], bank)
        expected = np.vstack([x[0]@((bank[2]+bank[1])/2), x[1]@((bank[1]+bank[0])/2),
                              x[2]@bank[0]])
        np.testing.assert_allclose(got, expected)

    def test_decode_no_teacher_and_cap(self):
        def scores(z, ids):
            last = z[:, 2:4].toarray().argmax(axis=1)
            a = (ids == 0) | (last == 0)
            return np.eye(2)[a.astype(int)]

        values, calls = decode(sparse.eye(2, format="csr"), ["STOP", "call"], scores)
        self.assertEqual((values, calls), ([("call",)*CAP, ("call",)], CAP+2))

    def test_unvisited_and_ties_keep_self(self):
        turns = [Turn(0, 0, (), ("a",)), Turn(0, 0, (), ())]
        x = sparse.eye(2, K, format="csr")
        model = {"centers": np.eye(K)}

        def fake(_, xx, arm, links=None):
            return ([("a",) if links and links[0] in [3, 4] else (), ()], 2)

        with patch("student.predict", side_effect=fake):
            self.assertEqual(choose(model, x, turns), [3, 1, 2, 3, 4, 5, 6, 7])

    def test_center_prediction(self):
        x = sparse.eye(10, format="csr")
        labels, centers = spherical(x)
        np.testing.assert_array_equal(labels, (x@centers.T).argmax(axis=1))
        with self.assertRaises(ValueError):
            predict({}, x, "unknown")


if __name__ == "__main__":
    unittest.main()
