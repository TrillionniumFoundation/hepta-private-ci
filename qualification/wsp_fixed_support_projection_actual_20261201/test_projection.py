"""Four public controls only; never opens the original matrix or weights."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
import unittest

import anchored_projection as P
import inner_primal as RN

RECORDS = []


def equality(A, c, p):
    work, audit = {}, {}
    op = P.Arithmetic(work)
    result = P.anchored_equalities(A, c, p, op, audit)
    RECORDS.append({'kind': 'equality', 'work': work, 'status': audit['status']})
    return result, audit


def proposal(A, inner, outer, parent, p, support, **kwargs):
    audit = {}
    try:
        result = P.project(A, inner, outer, parent, p, support, audit=audit, **kwargs)
        return result, audit
    finally:
        RECORDS.append({'kind': 'proposal', 'work': audit.get('arithmetic'),
                        'status': audit.get('status'),
                        'projection_attempts': audit.get('equality_projection_attempts')})


class ProjectionControls(unittest.TestCase):
    def test_full_rank_anchor_retains_null_component(self):
        root = Path(__file__).parent
        method = json.loads((root / 'METHOD_FREEZE.json').read_bytes())
        self.assertEqual(tuple(method['support_rows']), P.SUPPORT)
        self.assertEqual(F(method['one_proposal']['tau']), P.TAU)
        self.assertEqual(method['limits']['exact_fraction_retained_bits'], P.MAX_BITS)
        self.assertEqual(method['limits']['exact_primitive_attempt_cap'], P.MAX_PRIMITIVES)
        self.assertEqual(hashlib.sha256((root / 'inner_primal.py').read_bytes()).hexdigest(),
                         '41f2901e905fc43c28670dcce2c750fee21df89fa045277045d496ea21ff15a8')
        A, p = ((F(1), F(0), F(0)), (F(0), F(1), F(0))), (F(-1), F(4), F(7))
        result, audit = equality(A, (F(2), F(3)), p)
        self.assertEqual(result, (F(2), F(3), F(7)))
        self.assertNotEqual(result, (F(2), F(3), F(0)))
        self.assertEqual(p, (F(-1), F(4), F(7)))
        self.assertEqual(audit['correction'], [F(3), F(-1), F(0)])
        self.assertEqual(audit['reduction']['rank'], 2)
        self.assertEqual(audit['equalities_verified'], 2)

    def test_singular_and_distinct_farkas_scopes(self):
        A = ((F(1), F(0)), (F(2), F(0)))
        result, audit = equality(A, (F(1), F(2)), (F(0), F(3)))
        self.assertEqual(result, (F(1), F(3)))
        self.assertEqual(audit['reduction']['rank'], 1)
        self.assertEqual(audit['reduction']['free_columns_zero'], [1])
        mixed, a = proposal(A, (F(1), F(3)), (F(1), F(3)),
                            (F(2), F(0)), (F(0), F(0)), (0, 1))
        self.assertEqual(mixed['status'], 'COMPLETE_INCOMPATIBLE_EQUALITIES')
        self.assertFalse(mixed['nonnegative_witness'])
        self.assertFalse(mixed['original_inner_farkas'])
        self.assertEqual(a['representation'] if 'representation' in a else None, None)
        opposite = ((F(1),), (F(-1),))
        margin, _ = proposal(opposite, (F(0), F(0)), (F(0), F(0)),
                             (F(2),), (F(0),), (0, 1))
        self.assertTrue(margin['strengthened_inequality_farkas'])
        self.assertFalse(margin['original_inner_farkas'])
        self.assertFalse(margin['original_outer_farkas'])
        inner_only, _ = proposal(opposite, (F(1), F(1)), (F(0), F(0)),
                                 (F(2),), (F(0),), (0, 1))
        self.assertTrue(inner_only['original_inner_farkas'])
        self.assertFalse(inner_only['original_outer_farkas'])
        both, _ = proposal(opposite, (F(1), F(1)), (F(1), F(1)),
                           (F(2),), (F(0),), (0, 1))
        self.assertTrue(both['original_inner_farkas'])
        self.assertTrue(both['original_outer_farkas'])
        self.assertFalse(both['global_model_infeasibility_claim'])
        self.assertEqual(both['new_final_words'], 0)

    def test_direct_final_rounding_and_unchanged_rn_gate(self):
        work, audit = {}, {}
        op = P.Arithmetic(work)
        delta = F(1, 1 << 53) + F(1, 1 << 107)
        d = P.represent_direct((F(1),), (delta,), op, audit)
        double = RN.add_binary64(RN.round_binary64(F(1)), RN.round_binary64(delta))
        self.assertEqual(RN.rational_word(audit['words'][0]), F(1) + F(1, 1 << 52))
        self.assertEqual(RN.rational_word(double), F(1))
        self.assertEqual(d, (F(1, 1 << 52),))
        self.assertEqual((audit['attempts'], audit['completed']), (1, 1))
        raw = F(1, 1 << 54)
        second = {}
        represented = P.represent_direct((F(1),), (raw,), op, second)[0]
        self.assertEqual(raw - raw, 0)
        self.assertLess(represented - raw, 0)
        refusal = {}
        with self.assertRaises(OverflowError):
            P.represent_direct((F(0),), (F(1, 1 << 8192),), op, refusal)
        self.assertEqual(RN.MAX_BITS, 8192)
        self.assertEqual((refusal['attempts'], refusal['completed']), (1, 0))
        RECORDS.append({'kind': 'direct_representation', 'work': work,
                        'derived_words': 2, 'refused_rn_attempts': 1})

    def test_omitted_row_and_bounded_failure_never_retry(self):
        A, b = ((F(1), F(0)), (F(-1), F(0))), (F(0), F(0))
        q, p = (F(2), F(0)), (F(0), F(0))
        result, audit = proposal(A, b, b, q, p, (0,))
        self.assertEqual(result['status'], 'COMPLETE')
        self.assertFalse(result['accepted'])
        self.assertEqual(result['raw_delta']['negative_rows'], (1,))
        self.assertEqual(result['represented_delta']['negative_rows'], (1,))
        self.assertTrue(result['represented_delta']['within_B0_coordinate_box'])
        self.assertTrue(result['rounding_guard_applicable'])
        self.assertEqual(audit['rows_completed'], 2)
        self.assertEqual(audit['equality_projection_attempts'], 1)
        self.assertEqual(audit['representation']['completed'], 2)
        self.assertGreaterEqual(audit['represented_slacks'][0], 0)
        failure = {}
        with self.assertRaises(P.ArithmeticLimit):
            P.project(A, b, b, q, p, (0,), audit=failure, primitive_cap=30)
        self.assertEqual(failure['status'], 'FAILED_PREFIX')
        self.assertEqual(failure['equality_projection_attempts'], 1)
        self.assertEqual(failure['proposed_vectors_completed'], 0)
        self.assertEqual(failure['arithmetic']['primitives_completed'], 30)
        self.assertEqual(failure['arithmetic']['primitive_cap_refusals'], 1)
        self.assertEqual(p, (F(0), F(0)))
        RECORDS.append({'kind': 'bounded_failure', 'work': failure['arithmetic'],
                        'status': failure['status'], 'projection_attempts': 1})
        with self.assertRaises(ValueError):
            P.original_project(A, b, b, q, p, (F(1), F(0)), budget=lambda: None, audit={})


if __name__ == '__main__':
    started_cpu, started_wall = time.process_time(), time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ProjectionControls)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps({'schema': 'hepta-fixed48-projection-public-controls-v1',
                      'tests': result.testsRun, 'failures': len(result.failures),
                      'errors': len(result.errors), 'success': result.wasSuccessful(),
                      'records': RECORDS, 'original_files_opened': 0,
                      'original_projections': 0, 'fresh_quality_reads': 0,
                      'model_or_DP_calls': 0,
                      'self_cpu_before_final': time.process_time() - started_cpu,
                      'wall_before_final': time.monotonic() - started_wall,
                      'process_cpu_before_final': time.process_time(),
                      'timing_scope': 'self/wall counters start after imports; process CPU includes imports; CI overhead and final write are not measured'}, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
