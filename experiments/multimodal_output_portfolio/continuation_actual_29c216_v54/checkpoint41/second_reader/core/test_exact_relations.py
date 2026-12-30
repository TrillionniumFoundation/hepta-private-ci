"""Small analytic fixtures for the new checker, not future9e actual evidence."""
import copy
from fractions import Fraction as F
import math
from types import SimpleNamespace
import unittest
from exact_relations import (Audit, Rejected, P, B, fees, geometry, number,
                             interval, check_point, canonical_json, compare_geometry)
from original_joins import audit_selected_report


def pair(x):
    return {'n': str(x.numerator), 'd': str(x.denominator)}


def box(a, b):
    return {'lo': pair(a), 'hi': pair(b)}


def point(values, mu, variance, rad, lo, hi):
    raw = (mu + F(1, 8)*(1-hi), mu + F(1, 8)*(1-lo))
    return {'p': [pair(F(1, 16))]*16, 'values': [pair(v) for v in values],
            'h': pair(F(1, 4)), 'beta': pair(F(1, 2)), 'mu': pair(mu),
            'variance': pair(variance), 'radicand': pair(rad),
            'sqrt': {'lower': pair(lo), 'upper': pair(hi), 'bits': 96},
            'raw_value': box(*raw), 'value': box(*raw)}


class AnalyticRelations(unittest.TestCase):
    def setUp(self):
        self.old_isqrt = math.isqrt
        def forbidden(*args):
            raise AssertionError('The saved-word checker may not compute square roots')
        math.isqrt = forbidden

    def tearDown(self):
        math.isqrt = self.old_isqrt

    def test_perfect_risk_value(self):
        v = [F(0)]*8 + [F(3, 4)]*8
        rec = point(v, F(3, 8), F(9, 64), F(25, 16), F(5, 4), F(5, 4))
        self.assertEqual(check_point(rec, [F(1, 16)]*16, v, F(1, 4), F(1, 2), Audit()), (F(11, 32), F(11, 32)))

    def test_saved_irrational_square_endpoints(self):
        # Fixed decimal endpoint, checked only by integer square inequalities.
        n = 112045541949572279837463876454
        lo, hi = F(n, 1 << 96), F(n+1, 1 << 96)
        self.assertLess(lo*lo, 2)
        self.assertGreater(hi*hi, 2)
        v = [F(0)]*8 + [F(1)]*8
        rec = point(v, F(1, 2), F(1, 4), F(2), lo, hi)
        check_point(rec, [F(1, 16)]*16, v, F(1, 4), F(1, 2), Audit())
        bad = copy.deepcopy(rec); bad['sqrt']['upper'] = pair(lo)
        with self.assertRaises(Rejected):
            check_point(bad, [F(1, 16)]*16, v, F(1, 4), F(1, 2), Audit())

    def test_risk_support_and_layer_rejections(self):
        v = [F(0)]*8 + [F(3, 4)]*8
        rec = point(v, F(3, 8), F(9, 64), F(25, 16), F(5, 4), F(5, 4))
        with self.assertRaises(Rejected):
            check_point(rec, [F(1, 16)]*15+[F(1, 8)], v, F(1, 4), F(1, 2), Audit())
        with self.assertRaises(Rejected):
            check_point(rec, [F(1, 16)]*16, v, F(1, 2), F(1, 4), Audit())

    def test_full_and_sparse_geometry_by_closed_counts(self):
        f = fees({'emit': F(1, 1000), 'refine': P, 'root': 10*P,
                  'flow': 5*P, 'entry': P, 'reset': P, 'decision': P})
        full, sparse = geometry(f, False), geometry(f, True)
        self.assertEqual(len(full), 1+16*(1+16+1+16)+(1+16+16*16))
        self.assertEqual(len(sparse), 1+14+2*(1+16+1+16))
        self.assertEqual(sum(n['legal']['flow'] for n in full.values()), 50)
        self.assertEqual(sum(n['legal']['reset'] for n in full.values()), 17)
        self.assertEqual(sum(k == 'root/r' or k.startswith('root/r/') for k in full), 273)
        self.assertNotIn('root/r', sparse)
        self.assertTrue(all(not n['legal']['reset'] for n in full.values() if not n['remaining_flows']))
        self.assertEqual(full['root/r']['cash'], B-f['root']-2*P)
        self.assertEqual(full['root/f0']['cash'], B-f['root']-P-f['flow']-P)
        serialized = copy.deepcopy(full['root']); serialized['cash'] = pair(serialized['cash'])
        compare_geometry(serialized, full['root'], Audit())
        serialized['legal']['reset'] = False
        with self.assertRaises(Rejected):
            compare_geometry(serialized, full['root'], Audit())

    def test_exact_cash_boundary_and_integer_precision(self):
        f = fees({'emit': F(1, 1000), 'refine': P, 'root': B-P-F(1, 1000),
                  'flow': 5*P, 'entry': P, 'reset': P, 'decision': P})
        tree = geometry(f, False)
        self.assertEqual(list(tree), ['root'])
        self.assertEqual(tree['root']['legal'], {'stop': True, 'flow': False, 'reset': False})
        self.assertEqual(canonical_json(b'{"u64":18446744073709551615}')['u64'], (1 << 64)-1)
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}', b'{"x":-1e999}', b'{"x":[1e999]}'):
            with self.assertRaises(Rejected):
                canonical_json(raw)
        self.assertEqual(canonical_json(b'{"x":1e-30}')['x'], 1e-30)
        for bad in ({'n': '01', 'd': '1'}, {'n': '1', 'd': '0'}, {'n': '2', 'd': '4'}):
            with self.assertRaises(Rejected):
                number(bad)
        with self.assertRaises(Rejected):
            interval(box(F(1), F(0)))

    def test_selected_report_same_sequence_different_pins_rejected(self):
        # Synthetic saved metadata demonstrates the peer's unchanged-key/sequence counterexample.
        entry = {'name': '000001.json', 'sequence': 1, 'label': 'jw.complete_initial_value',
                 'phase': 'jw_current_initial', 'bytes': 17, 'sha256': 'a'*64}
        name = 'parent_selected/evidence/blobs/' + 'b'*64 + '.zlib'
        member = {'bytes': 23, 'sha256': 'c'*64}
        index_pin = {'bytes': 31, 'sha256': 'd'*64}
        original = SimpleNamespace(index_pin=index_pin, selected={1}, entries={1: entry},
                                   blobs={name}, archive=SimpleNamespace(read_pins={name: member}))
        report = {'schema': 'ndu.four-modal.saved-frontier-enclosure.v1.selected-originals',
                  'original_index': index_pin, 'selected_records': [{'entry': entry,
                      'typed_validation': {}, 'dense_expansion': {}}],
                  'copied_CAS_members': {name.removeprefix('parent_selected/'): member},
                  'embedded_original_ACKs_checked': 0, 'all_other_typed_graphs_revalidated_here': False,
                  'complete_parent_reader_actual_is_mandatory': True,
                  'live_constructors': 0, 'new_scientific_calls': 0}
        audit_selected_report(original, report, Audit())
        for key, replacement in [('bytes', 18), ('sha256', 'e'*64), ('label', 'different'),
                                 ('phase', 'different'), ('name', '000002.json'), ('sequence', True)]:
            bad = copy.deepcopy(report); bad['selected_records'][0]['entry'][key] = replacement
            with self.assertRaises(Rejected):
                audit_selected_report(original, bad, Audit())
        for key, replacement in [('bytes', 24), ('sha256', 'e'*64)]:
            bad = copy.deepcopy(report)
            bad['copied_CAS_members'][name.removeprefix('parent_selected/')][key] = replacement
            with self.assertRaises(Rejected):
                audit_selected_report(original, bad, Audit())
        for key, replacement in [('schema', 'wrong'), ('original_index', member),
                                 ('complete_parent_reader_actual_is_mandatory', False), ('live_constructors', False)]:
            bad = copy.deepcopy(report); bad[key] = replacement
            with self.assertRaises(Rejected):
                audit_selected_report(original, bad, Audit())


if __name__ == '__main__':
    unittest.main()
