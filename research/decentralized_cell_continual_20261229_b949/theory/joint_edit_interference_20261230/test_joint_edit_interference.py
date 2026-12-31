import json
import unittest
from fractions import Fraction as F
from itertools import product

from joint_edit_interference import select_joint_edits as select_exact


def select_joint_edits(*args, **kwargs):
    # These arithmetic fixtures explicitly declare zero common work cost
    # unless the case supplies a nonzero value. This is not real work data.
    kwargs.setdefault('common_cost_upper_bound', 0)
    return select_exact(*args, **kwargs)


class JointEditTests(unittest.TestCase):
    def test_each_edit_improves_but_joint_edit_harms(self):
        # w=0, optimum=1, two distinct deltas 3/2 and 5/4.
        r = select_joint_edits([[1]], [1], [0], [[6], [5]], [0] * 4, scale=4)
        self.assertEqual(r.single_edit_gains, (F(3, 8), F(15, 32)))
        combined_gain = sum(r.single_edit_gains) - r.interaction_matrix[0][1]
        self.assertEqual(combined_gain, F(-33, 32))
        self.assertEqual((r.mask, r.words, r.quadratic_gain), (2, (5,), F(15, 32)))

    def test_joint_edit_succeeds_after_two_negative_single_edits(self):
        r = select_joint_edits([[1]], [1], [0], [[3], [-2]], [0] * 4, scale=1)
        self.assertEqual(r.single_edit_gains, (F(-3, 2), F(-4)))
        self.assertEqual((r.mask, r.words, r.quadratic_gain), (3, (1,), F(1, 2)))

    def test_orthogonal_edits_are_additive(self):
        r = select_joint_edits([[2, 0], [0, 3]], [2, 3], [0, 0],
                               [[1, 0], [0, 1]], [0] * 4, scale=1)
        self.assertEqual(r.interaction_matrix[0][1], 0)
        self.assertEqual(r.quadratic_gain, sum(r.single_edit_gains))
        self.assertEqual(r.mask, 3)

    def test_complete_cost_changes_selection_and_empty_wins_zero_tie(self):
        raw = dict(matrix=[[1]], linear=[1], baseline_words=[0],
                   edit_words=[[3], [-2]], scale=1)
        r = select_joint_edits(**raw, cost_upper_bounds=[0, 0, 0, F(3, 4)])
        self.assertEqual((r.mask, r.conservative_incremental_gain), (0, 0))
        r = select_joint_edits(**raw, cost_upper_bounds=[0, 0, 0, F(1, 2)])
        self.assertEqual((r.mask, r.words), (0, (0,)))

    def test_word_range_is_checked_on_the_actual_joint_words(self):
        r = select_joint_edits([[1]], [5], [0], [[2], [3]], [0] * 4,
                               scale=1, minimum_word=-3, maximum_word=3)
        self.assertEqual((r.feasible_masks, r.word_range_refusals), (3, 1))
        self.assertEqual((r.mask, r.words), (2, (3,)))

    def test_exact_stats_identity_against_independent_raw_row_loss(self):
        # Independent oracle uses original weighted rows and anchor loss,
        # never the helper's matrix, gradient or interaction computation.
        rows = [((1, 0), 2, F(1, 2)), ((1, 2), -1, F(3, 2)),
                ((-1, 1), 1, F(5, 4))]
        anchor, lam, norm, scale = (F(1, 3), F(-2, 3)), F(2, 5), F(13, 4), 4
        a = [[sum(weight * x[i] * x[j] for x, y, weight in rows) / norm
              + (lam if i == j else 0) for j in range(2)] for i in range(2)]
        b = [sum(weight * x[i] * y for x, y, weight in rows) / norm
             + lam * anchor[i] for i in range(2)]

        def row_loss(words):
            w = [F(x, scale) for x in words]
            data = sum(weight * (x[0] * w[0] + x[1] * w[1] - y) ** 2
                       for x, y, weight in rows) / (2 * norm)
            return data + lam * sum((u - v) ** 2 for u, v in zip(w, anchor)) / 2

        cases = masks = 0
        for base in product([-4, 0, 4], repeat=2):
            for edits in [((1, 0), (0, 1), (2, -1), (-1, -2)),
                          ((-2, 0), (1, 1), (0, -3), (2, 2)),
                          ((3, -1), (2, 0), (-2, 1), (1, -3))]:
                costs = [F(mask.bit_count(), 200) for mask in range(16)]
                r = select_joint_edits(a, b, base, edits, costs, scale=scale)
                oracle = []
                for mask in range(16):
                    selected = [i for i in range(4) if mask & (1 << i)]
                    words = tuple(base[j] + sum(edits[i][j] for i in selected) for j in range(2))
                    gain = row_loss(base) - row_loss(words)
                    expanded = sum((r.single_edit_gains[i] for i in selected), F(0))
                    expanded -= sum((r.interaction_matrix[i][j] for i in selected
                                     for j in selected if i < j), F(0))
                    self.assertEqual(gain, expanded)
                    oracle.append((gain - costs[mask], -costs[mask], -len(selected), -mask))
                    masks += 1
                expected = max(oracle)
                self.assertEqual((r.conservative_incremental_gain, -r.cost_upper_bound,
                                  -r.mask.bit_count(), -r.mask), expected)
                self.assertEqual(r.quadratic_gain, row_loss(base) - row_loss(r.words))
                cases += 1
        self.assertEqual((cases, masks), (27, 432))
        print(json.dumps({'independent_row_objective_cases': cases,
                          'all_subset_identity_checks': masks}, sort_keys=True))

    def test_rejects_duplicate_payload_missing_cost_and_invalid_objective(self):
        bad = [([[1]], [1], [0], [[1], [1]], [0] * 4),
               ([[1]], [1], [0], [[1]], [0]),
               ([[1]], [1], [0], [[0]], [0, 0]),
               ([[1]], [1], [0], [[1]], [0, -1]),
               ([[1]], [1], [0], [[1]], [1, 1]),
               ([[0, 1], [1, 0]], [1, 1], [0, 0], [], [0]),
               ([[1, 1], [0, 1]], [1, 1], [0, 0], [], [0]),
               ([[1.0]], [1], [0], [[1]], [0, 0]),
               ([[1]], [1], [False], [[1]], [0, 0])]
        for args in bad:
            with self.subTest(args=args), self.assertRaises(ValueError):
                select_joint_edits(*args)

    def test_semidefinite_null_directions_and_empty_candidate_set(self):
        r = select_joint_edits([[0, 0], [0, 1]], [0, 1], [0, 0],
                               [[1, 0], [0, 1]], [0] * 4, scale=1)
        self.assertEqual((r.mask, r.words), (2, (0, 1)))
        r = select_joint_edits([[1]], [1], [0], [], [0], scale=1)
        self.assertEqual((r.mask, r.feasible_masks, r.conservative_incremental_gain), (0, 1, 0))

    def test_common_search_cost_is_charged_even_when_every_edit_is_refused(self):
        r = select_joint_edits([[1]], [1], [0], [[1]], [0, 0], scale=1,
                               common_cost_upper_bound=F(3, 4))
        self.assertEqual((r.mask, r.conservative_incremental_gain,
                          r.conservative_total_gain), (1, F(1, 2), F(-1, 4)))
        r = select_joint_edits([[1]], [1], [0], [[3]], [0, 0], scale=1,
                               common_cost_upper_bound=F(3, 4))
        self.assertEqual((r.mask, r.conservative_incremental_gain,
                          r.conservative_total_gain), (0, 0, F(-3, 4)))
        with self.assertRaises(ValueError):
            select_joint_edits([[1]], [1], [0], [], [0], common_cost_upper_bound=-1)
        with self.assertRaises(TypeError):
            select_exact([[1]], [1], [0], [], [0])


if __name__ == '__main__':
    unittest.main(verbosity=2)
