"""Exact analytic controls; no model call, user trace, training benchmark or new task N."""
from dataclasses import replace
from fractions import Fraction as F
import itertools
import unittest
from contract import (Batch, Ledger, coordinate_contract, digest, from_rows,
                      is_psd, mat, matrix_json, mul, norm2, psd_rank, scale, solve, transpose)


def contract(**changes):
    args = dict(encoder_sha256='1'*64, feature_schema_sha256='2'*64,
                output_schema_sha256='3'*64, scope='analytic-reference-only',
                feature_dim=3, output_dim=2, ridge_lambda='2/5')
    args.update(changes)
    return coordinate_contract(**args)


X = [[1, 0, 1], [1, 1, 0], [1, 2, 1], [1, -1, 2], [1, 3, -1], [1, -2, -1]]
Y = [[1, 0], [0, 2], [3, -1], [-2, 1], [4, 2], [1, -3]]
IDS = ['declared-sample-%d' % i for i in range(6)]


def one(contract_value, selected, key):
    return from_rows(contract_value, key, [IDS[i] for i in selected],
                     [X[i] for i in selected], [Y[i] for i in selected])


def ledger_for(parts, c=None):
    c = c or contract()
    ledger = Ledger(c)
    for i, part in enumerate(parts):
        ledger.add(one(c, part, 'declared-batch-%d' % i))
    return ledger


class Qualifier(unittest.TestCase):
    def test_all_client_orders_and_partitions_match_central(self):
        full = ledger_for([range(6)])
        expected = full.fit()
        for parts in ([range(6)], [[0], [1, 2, 3], [4, 5]], [[0, 2], [1, 4], [3, 5]]):
            for order in itertools.permutations(parts):
                ledger = ledger_for(order)
                self.assertEqual(ledger.totals(), full.totals())
                self.assertEqual(ledger.fit(), expected)
                self.assertTrue(ledger.certificate(expected)['exact_normal_equation'])

    def test_retry_is_idempotent_conflict_and_cross_batch_overlap_refused(self):
        c = contract(); ledger = Ledger(c); a = one(c, [0, 1], 'same-key')
        self.assertEqual(ledger.add(a), 'ADDED')
        original = ledger.totals()
        self.assertEqual(ledger.add(a), 'IDEMPOTENT_RETRY')
        self.assertEqual(ledger.totals(), original)
        with self.assertRaisesRegex(ValueError, 'BATCH_KEY_CONTENT_CONFLICT'):
            ledger.add(one(c, [2, 3], 'same-key'))
        with self.assertRaisesRegex(ValueError, 'DECLARED_SAMPLE_OVERLAP'):
            ledger.add(one(c, [1, 2], 'other-key'))
        self.assertEqual(ledger.totals(), original)

    def test_coordinate_output_encoder_scope_or_lambda_change_refused(self):
        c = contract(); ledger = Ledger(c)
        variants = [{'encoder_sha256': '4'*64}, {'feature_schema_sha256': '5'*64},
                    {'output_schema_sha256': '6'*64}, {'scope': 'other-scope'}, {'ridge_lambda': '1/2'}]
        for changes in variants:
            with self.assertRaisesRegex(ValueError, 'COORDINATE_OR_OBJECTIVE_CONTRACT_MISMATCH'):
                ledger.add(one(contract(**changes), [0, 1], 'bad-key'))
        self.assertEqual(ledger.batches, {})

    def test_exact_retraction_matches_never_ingested_remaining_rows(self):
        c = contract(); ledger = ledger_for([[0, 1], [2, 3], [4, 5]], c)
        a = ledger.batches['declared-batch-1']
        with self.assertRaisesRegex(ValueError, 'EXACT_RETRACTION_IDENTITY'):
            ledger.retract(a.batch_key, '0'*64)
        ledger.retract(a.batch_key, a.sha256)
        expected = ledger_for([[0, 1, 4, 5]], c)
        self.assertEqual(ledger.totals(), expected.totals())
        self.assertEqual(ledger.fit(), expected.fit())
        with self.assertRaisesRegex(ValueError, 'EXACT_RETRACTION_IDENTITY'):
            ledger.retract(a.batch_key, a.sha256)

    def test_residual_certificate_bounds_exact_suboptimality(self):
        ledger = ledger_for([[0, 2], [1, 4], [3, 5]])
        optimum = ledger.fit()
        rounded = tuple(tuple(F((v*16).__floor__(), 16) for v in row) for row in optimum)
        certificate = ledger.certificate(rounded)
        gap = ledger.objective(rounded) - ledger.objective(optimum)
        self.assertGreater(gap, 0)
        self.assertLessEqual(gap, F(certificate['empirical_objective_gap_upper_bound']))
        a, _ = ledger.normal_equation()
        r = mat(certificate['residual'])
        exact_residual_gap = sum((v*w for ar, br in zip(r, solve(a, r)) for v, w in zip(ar, br)), F(0))
        self.assertEqual(gap, exact_residual_gap)
        self.assertFalse(certificate['certificate_uses_linear_solve'])

    def test_ridge_per_batch_instead_of_per_row_changes_target(self):
        c = contract(feature_dim=1, output_dim=1, ridge_lambda=1)
        def build(parts):
            ledger = Ledger(c)
            for j, ids in enumerate(parts):
                ledger.add(from_rows(c, 'b%d' % j, ['s%d' % i for i in ids], [[1] for _ in ids], [[1] for _ in ids]))
            return ledger
        full, split = build([range(6)]), build([[0, 1], [2, 3], [4, 5]])
        self.assertEqual(full.fit(), ((F(1, 2),),))
        self.assertEqual(full.fit(), split.fit())
        # Incorrect for the registered mean-loss objective: sum G + (#batches)*lambda.
        self.assertEqual(F(6, 6+len(full.batches)), F(6, 7))
        self.assertEqual(F(6, 6+len(split.batches)), F(2, 3))
        self.assertNotEqual(F(6, 7), F(2, 3))

    def test_average_of_client_minimizers_is_not_global_minimizer(self):
        c = contract(feature_dim=1, output_dim=1, ridge_lambda=1)
        a, b, joint = Ledger(c), Ledger(c), Ledger(c)
        ba = from_rows(c, 'a', ['a'], [[1]], [[1]])
        bb = from_rows(c, 'b', ['b'], [[2]], [[1]])
        a.add(ba); b.add(bb); joint.add(ba); joint.add(bb)
        self.assertEqual((a.fit()[0][0]+b.fit()[0][0])/2, F(9, 20))
        self.assertEqual(joint.fit()[0][0], F(3, 7))

    def test_single_record_statistics_can_disclose_original_feature(self):
        c = contract(feature_dim=2, output_dim=1)
        batch = from_rows(c, 'known-single-label', ['a'], [[2, -3]], [[1]])
        self.assertEqual([r[0] for r in batch.h], [F(2), F(-3)])
        self.assertEqual(batch.n, 1)

    def test_fresh_ids_for_content_clones_are_not_sybil_detection(self):
        original = ledger_for([range(6)]); before = original.fit()
        clone = from_rows(original.contract, 'different-key', ['clone-%d' % i for i in range(6)], X, Y)
        self.assertEqual(original.add(clone), 'ADDED')
        self.assertEqual(original.totals()['n'], 12)
        self.assertEqual(original.fit(), before)
        self.assertFalse(original.certificate(before)['population_or_new_capability_claim'])

    def test_invalid_statistics_and_noncanonical_objective_refused(self):
        c = contract(); ledger = Ledger(c); good = one(c, [0, 1], 'a')
        bad_g = ((F(-1), F(0), F(0)), (F(0), F(1), F(0)), (F(0), F(0), F(1)))
        with self.assertRaisesRegex(ValueError, 'JOINT_SECOND_MOMENTS_NOT_PSD'):
            ledger.add(replace(good, g=bad_g))
        with self.assertRaisesRegex(ValueError, 'UNIQUE_DECLARED_SAMPLE_IDS'):
            ledger.add(replace(good, sample_ids=('same', 'same')))
        with self.assertRaisesRegex(ValueError, 'POSITIVE_RIDGE'):
            Ledger({**c, 'ridge_lambda': '0'})
        with self.assertRaisesRegex(ValueError, 'CANONICAL_CONTRACT_REQUIRED'):
            Ledger({**c, 'data_authentication_claimed': True})
        self.assertTrue(is_psd(((F(1), F(1)), (F(1), F(1)))))
        self.assertTrue(is_psd(((F(0), F(0)), (F(0), F(0)))))
        self.assertFalse(is_psd(((F(0), F(1)), (F(1), F(0)))))

    def test_moment_rank_cannot_exceed_declared_rows(self):
        c = contract(feature_dim=1, output_dim=1)
        # PSD alone accepts I_2, but one row [x,y] cannot have rank-two moments.
        bad = Batch(digest(c), 'impossible-one-row', ('a',), 1,
                    ((F(1),),), ((F(0),),), ((F(1),),))
        self.assertEqual(psd_rank(((F(1), F(0)), (F(0), F(1)))), 2)
        with self.assertRaisesRegex(ValueError, 'MOMENT_RANK_EXCEEDS_DECLARED_ROWS'):
            Ledger(c).add(bad)
        # Rank and PSD are only necessary for rational-row realizability.
        # A real row [sqrt(2),0] exists here; a rational row does not.
        declared = replace(bad, batch_key='necessary-checks-only',
                           g=((F(2),),), yy=((F(0),),))
        ledger = Ledger(c)
        ledger.add(declared)
        self.assertFalse(ledger.certificate(ledger.fit())['rational_row_realizability_claim'])

    def test_derived_weight_denominator_can_exceed_original_input_bound(self):
        c = contract(feature_dim=1, output_dim=1, ridge_lambda=10**18)
        ledger = Ledger(c)
        ledger.add(from_rows(c, 'bounded-inputs', ['a'], [[1]], [[1]]))
        w = ledger.fit()
        self.assertEqual(w, ((F(1, 10**18 + 1),),))
        certificate = ledger.certificate(w)
        self.assertTrue(certificate['exact_normal_equation'])
        self.assertEqual(certificate['empirical_objective_gap_upper_bound'], '0')
        with self.assertRaisesRegex(ValueError, 'INPUT_RATIONAL_BOUND'):
            from_rows(c, 'unbounded-input', ['b'], [[F(1, 10**18 + 1)]], [[1]])


if __name__ == '__main__':
    unittest.main()
