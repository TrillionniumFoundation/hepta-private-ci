"""Two public toy controls. Definition only until protocol review/freeze."""
from fractions import Fraction
import struct
import unittest

from exact_screen import Row, SemanticLabel, screen


def w(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]


def h(first=0.0):
    return struct.pack('<49d', first, *([0.0] * 47), 1.0)


def radius_anchor(first):
    return (w(first),) + (w(0.0),) * 146


def exact(record):
    return Fraction(int(record['numerator_hex'], 16), int(record['denominator_hex'], 16))


def run_toy(rows, q, labels=()):
    work, ledger = {}, []
    result = screen(rows, q, labels, work, lambda: None,
                    lambda kind, record: ledger.append((kind, record)))
    return result, work, ledger


class FixedWitnessControls(unittest.TestCase):
    def test_known_support1_and_support2_certificates(self):
        # Independent geometry: delta_bias>=1 cannot fit radius1/2.
        single, _, _ = run_toy([Row(0, 0, 0, 'TOY', 1, h(), w(1.0))], radius_anchor(1.0))
        self.assertEqual(exact(single['radius_squared']), Fraction(1, 4))
        self.assertEqual(exact(single['strongest_single']['necessary_radius_squared']), 1)
        self.assertEqual(single['single_ball_exclusion_count'], 1)

        # Independent Farkas sum: delta_bias>=1 and -delta_bias>=1 =>0>=2.
        # Radius2 allows either row alone; the pair is the obstruction.
        same = h(-0.0)
        rows = [Row(0, 0, 0, 'TOY', 1, same, w(1.0)),
                Row(1, 0, 1, 'TOY', -1, same, w(1.0))]
        masks = (True, False, False, False, True, True)
        labels = [SemanticLabel(0, 0, 0, same, 4, masks, w(0.5)),
                  SemanticLabel(0, 1, 0, same, 4, masks, w(-0.5))]
        pair, work, _ = run_toy(rows, radius_anchor(4.0), labels)
        self.assertEqual(pair['single_ball_exclusion_count'], 0)
        self.assertEqual(pair['pair_Farkas_count'], 1)
        self.assertEqual(exact(pair['first_same_H_pair']['alpha']), 2)
        self.assertEqual(pair['first_same_H_pair']['lexicographic_row_pair'], [0, 1])
        self.assertTrue(pair['first_same_H_pair']['A_transpose_lambda_is_exactly_zero'])
        self.assertIsNotNone(pair['semantic_opposite_target_alias'])
        self.assertEqual(work['unique_H_norms_completed'], 1)
        self.assertEqual(work['H_norm_cache_hits'], 1)
        self.assertFalse(pair['source_authority'])
        self.assertFalse(pair['whole_F64_policy_family_excluded'])

    def test_support3_counterexample_and_closed_ball_equality(self):
        rows = [Row(0, 0, 0, 'TOY', 1, h(-1.0), w(1.0)),
                Row(1, 0, 1, 'TOY', 1, h(1.0), w(1.0)),
                Row(2, 0, 2, 'TOY', -1, h(0.0), w(1.0))]
        limited, _, _ = run_toy(rows, radius_anchor(20.0))
        self.assertTrue(limited['no_exclusion_in_fixed_proxy_family'])
        self.assertIsNone(limited['proxy_feasible'])
        self.assertFalse(limited['complete_feasibility_algorithm'])
        # This separate integer oracle proves the toy system really is infeasible.
        oriented_rows = ((-1, 1), (1, 1), (0, -1))
        lam = (1, 1, 2)
        self.assertEqual(tuple(sum(c * a[j] for c, a in zip(lam, oriented_rows)) for j in (0, 1)), (0, 0))
        self.assertEqual(sum(lam), 4)

        # Closed-ball equality is feasible at delta_bias=1, and must not exclude.
        boundary, _, _ = run_toy([Row(0, 0, 0, 'TOY', 1, h(), w(1.0))], radius_anchor(2.0))
        self.assertEqual(exact(boundary['radius_squared']), 1)
        self.assertEqual(exact(boundary['strongest_single']['necessary_radius_squared']), 1)
        self.assertEqual(boundary['single_ball_exclusion_count'], 0)
        self.assertTrue(boundary['no_exclusion_in_fixed_proxy_family'])


if __name__ == '__main__':
    unittest.main()
