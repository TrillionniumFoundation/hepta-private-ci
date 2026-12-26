import unittest
from fractions import Fraction as Q
import numpy as np
from loss_trial import contrast, pairs, vote


class Decomposition(unittest.TestCase):
    def test_alignment(self):
        p = ((0, 2), (1,), (3,))
        names = ("a", "a", "b", "b")
        r = {p[0]: {"a": Q(1, 2), "b": Q(1, 4)}, p[1]: {"a": Q(1), "b": Q()},
             p[2]: {"a": Q(0), "b": Q(1)}}
        self.assertEqual(pairs(r, names, p), (Q(11, 16), Q(7, 16)))
        with self.assertRaises(ValueError):
            pairs(r, names, p[:2])

    def test_votes_ties_and_invalid(self):
        label = [np.array(x) for x in ((2, 0, 1), (0, 1, 1), (0, 1, 0))]
        np.testing.assert_array_equal(vote(label, [2, 1, 1], 3), np.array([0, 0, 1]))
        with self.assertRaises(ValueError):
            vote(label, [2, 1, 1], 2)
        with self.assertRaises(ValueError):
            vote(label, [2, 1], 3)

    def test_signed_paths(self):
        a = dict(calibration=Q(1), known=Q(1, 2), independent=Q(1, 4), held_mean=Q(1, 5),
                 source_student=Q(2, 3), held_student=Q(0))
        b = {k: Q(1, 2) for k in a}
        res = contrast(a, b)
        self.assertEqual(res["known_to_source_student"], Q(1, 6))
        self.assertEqual(res["calibration_to_known"], Q(-1, 2))
        self.assertEqual(res["independent_to_held_mean"], Q(-1, 20))
        self.assertEqual(res["held_student"], Q(-1, 2))
