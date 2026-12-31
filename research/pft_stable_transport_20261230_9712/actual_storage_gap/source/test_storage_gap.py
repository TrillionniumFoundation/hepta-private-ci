"""Small independent hand/oracle cases and one synthetic dimension-cap case."""
import json
import unittest
from fractions import Fraction as Q

import numpy as np

from storage_gap import LimitError, audit_storage_gap


def fixture(d=1, rows=(0,), n=1):
    m = len(rows)
    return dict(a0=np.zeros(d, dtype=np.float64), a1=np.zeros(d, dtype=np.float64),
                v=np.zeros(d, dtype=np.float64), w=np.ones(m, dtype=np.float64),
                C=np.full((n, m), 6.0, dtype=np.float64), D=np.zeros((n, m), dtype=np.float64),
                u=1.0, old_w1=np.zeros((d, d), dtype=np.float32),
                new_w1=np.zeros((d, d), dtype=np.float32),
                old_w3=np.zeros(d, dtype=np.float32), new_w3=np.zeros(d, dtype=np.float32),
                rows=np.asarray(rows, dtype=np.int64))


def oracle(data):
    """Deliberately use Fraction per coordinate on tiny synthetic inputs only."""
    f = lambda x: Q(float(x))
    u = f(data['u'])
    rows = {int(row): j for j, row in enumerate(data['rows'])}
    kappa = [max([Q(0)] + [Q(6) - f(data['C'][i, j]) - u*f(data['D'][i, j])
                           for i in range(data['C'].shape[0])]) for j in range(len(rows))]
    output = {}
    for block in ('body', 'head'):
        stored_sq = ideal_sq = gap_sq = Q(0)
        for row in range(data['a0'].size):
            j = rows.get(row)
            indices = range(data['a0'].size) if block == 'body' else (0,)
            for i in indices:
                if block == 'body':
                    stored = f(data['new_w1'][row, i]) - f(data['old_w1'][row, i])
                    target = Q(0) if j is None else ((f(data['a0'][i])+u*f(data['a1'][i]))
                              * f(data['w'][j]) + f(data['v'][i])*kappa[j])
                else:
                    stored = f(data['new_w3'][row]) - f(data['old_w3'][row])
                    target = Q(0) if j is None else (Q(1)/u-Q(1))*f(data['w'][j])
                stored_sq += stored*stored
                ideal_sq += target*target
                gap_sq += (stored-target)**2
        output[block] = dict(stored_update_sq=stored_sq, ideal_update_sq=ideal_sq,
                             storage_gap_sq=gap_sq)
    output['total'] = {key: output['body'][key]+output['head'][key] for key in output['body']}
    return output


class StorageGapControls(unittest.TestCase):
    def check_oracle(self, data):
        expected = oracle(data)
        originals = {key: value.tobytes() for key, value in data.items() if isinstance(value, np.ndarray)}
        trace = {}
        result = audit_storage_gap(**data, expected_proxy_sq=expected['total']['ideal_update_sq'], trace=trace)
        for block in ('body', 'head', 'total'):
            for key, value in expected[block].items():
                self.assertEqual(result[block][key], value)
        for key, value in originals.items():
            self.assertEqual(data[key].tobytes(), value)
        self.assertEqual(trace['status'], 'completed')
        self.assertEqual(trace['work'], result['work'])
        self.assertEqual(json.loads(json.dumps(trace, allow_nan=False)), trace)
        for key, norm in (('stored_norm_interval', 'stored_update_sq'),
                          ('ideal_norm_interval', 'ideal_update_sq'), ('gap_norm_interval', 'storage_gap_sq')):
            lo, hi = result['bounds'][key]
            self.assertLessEqual(lo*lo, result['total'][norm])
            self.assertGreaterEqual(hi*hi, result['total'][norm])
        energy_diff = abs(result['total']['stored_update_sq'] - result['total']['ideal_update_sq'])
        self.assertLessEqual(energy_diff, result['bounds']['absolute_energy_difference_upper'])
        return result

    def test_exact_hand_matrix_orientation_and_head(self):
        data = fixture(2, (1,))
        data.update(a0=np.array([1., -1.]), a1=np.array([0., 2.]),
                    v=np.array([3., 1.]), w=np.array([2.]), u=.5)
        data['C'][0, 0] = 5.
        data['new_w1'][1] = [5., 1.]
        data['new_w3'][1] = 2.
        out = self.check_oracle(data)
        self.assertEqual(out['body']['ideal_update_sq'], Q(26))
        self.assertEqual(out['head']['ideal_update_sq'], Q(4))
        self.assertEqual(out['total'], {'stored_update_sq':Q(30), 'ideal_update_sq':Q(30), 'storage_gap_sq':Q(0)})

    def test_stored_update_is_exact_new_minus_old(self):
        data = fixture()
        data['a0'][0] = 1.25
        data['old_w1'][0, 0] = 2**24
        data['new_w1'][0, 0] = 2**24 + 2
        out = self.check_oracle(data)
        self.assertEqual(out['body']['stored_update_sq'], Q(4))
        self.assertEqual(out['body']['ideal_update_sq'], Q(25, 16))
        self.assertEqual(out['body']['storage_gap_sq'], Q(9, 16))

    def test_f32_rounding_gap_is_not_rounded_back_to_zero(self):
        data = fixture()
        data['a0'][0] = 2.0**-25
        data['old_w1'][0, 0] = data['new_w1'][0, 0] = 1.
        out = self.check_oracle(data)
        self.assertEqual(out['body']['stored_update_sq'], Q(0))
        self.assertEqual(out['body']['storage_gap_sq'], Q(1, 2**50))
        self.assertEqual(out['bounds']['signed_energy_difference'], -Q(1, 2**50))

    def test_non_dyadic_reciprocal_head_exact_one_third(self):
        data = fixture()
        data['u'] = .75
        data['new_w3'][0] = np.float32(1.0/3.0)
        out = self.check_oracle(data)
        self.assertEqual(out['head']['ideal_update_sq'], Q(1, 9))
        self.assertEqual(out['head']['storage_gap_sq'], Q(1, 9*2**50))
        self.assertEqual(out['head']['stored_update_sq'], Q(11184811**2, 2**50))

    def test_signed_zero_distinguishes_bitwise_and_real_changes(self):
        data = fixture(2, (1,))
        data['a0'][0] = -0.0
        data['new_w1'][0, 0] = -0.0
        data['new_w3'][0] = -0.0
        out = self.check_oracle(data)
        self.assertEqual(out['total']['storage_gap_sq'], Q(0))
        self.assertIs(out['body']['unselected_bitwise_unchanged'], False)
        self.assertIs(out['head']['unselected_bitwise_unchanged'], False)

    def test_subnormal_f32_and_unselected_changes_are_included(self):
        data = fixture(2, (1,))
        tiny = np.array([1], dtype=np.uint32).view(np.float32)[0]
        data['new_w1'][0, 0] = tiny
        data['new_w3'][0] = tiny
        out = self.check_oracle(data)
        self.assertEqual(out['body']['unselected_update_sq'], Q(1, 2**298))
        self.assertEqual(out['head']['unselected_update_sq'], Q(1, 2**298))
        self.assertEqual(out['total']['storage_gap_sq'], Q(1, 2**297))

    def test_multiple_max_lines_and_negative_head_coefficients(self):
        data = fixture(3, (0, 2), 3)
        data.update(a0=np.array([1.25, -.5, 2.]), a1=np.array([-1., 2., .25]),
                    v=np.array([.5, -2., 1.]), w=np.array([1., -2.]), u=.75)
        data['C'][:] = [[6., 7.], [5., 5.5], [9., 4.]]
        data['D'][:] = [[-1., 2.], [1., -2.], [-4., 1.]]
        data['new_w1'][:] = [[1., 2., 3.], [.5, 0., -1.], [3., -2., 1.]]
        data['old_w1'][:] = [[.25, 0., 1.], [0., 0., 0.], [-1., 2., .5]]
        data['new_w3'][:] = [1., .25, -1.]
        self.check_oracle(data)

    def test_empty_constraint_set_and_zero_selected_w_entry(self):
        data = fixture(2, (0, 1), 0)
        data['w'][:] = [1., 0.]
        data['a0'][:] = [1., 2.]
        data['v'][:] = [10., -10.]
        out = self.check_oracle(data)
        self.assertEqual(out['body']['ideal_update_sq'], Q(5))
        self.assertEqual(out['work']['constraint_lines_completed'], 0)

    def test_extreme_finite_f64_exponents_use_exact_integers(self):
        data = fixture(2, (0, 1))
        largest = float(np.finfo(np.float64).max)
        tiniest = np.array([1], dtype=np.uint64).view(np.float64)[0]
        data.update(a0=np.array([largest, tiniest]), a1=np.array([tiniest, largest]),
                    v=np.array([largest, tiniest]), w=np.array([tiniest, largest]), u=tiniest)
        data['C'][:] = [[-largest, tiniest]]
        data['D'][:] = [[-tiniest, -largest]]
        out = self.check_oracle(data)
        self.assertGreater(out['work']['maximum_integer_bits_completed'], 8192)
        self.assertLessEqual(out['work']['maximum_integer_bits_completed'], 16384)

    def test_full_synthetic_caps_without_per_element_fractions(self):
        data = fixture(768, tuple(range(768)), 43)
        trace = {}
        out = audit_storage_gap(**data, trace=trace)
        self.assertEqual(out['total'], {'stored_update_sq':Q(0), 'ideal_update_sq':Q(0), 'storage_gap_sq':Q(0)})
        self.assertEqual(out['work']['body_entries_completed'], 768**2)
        self.assertEqual(out['work']['head_entries_completed'], 768)
        self.assertEqual(out['work']['constraint_lines_completed'], 43*768)
        self.assertEqual(out['work']['f32_values_decoded'], 2*(768**2+768))
        self.assertLess(out['work']['fraction_results_completed'], 64)
        self.assertEqual(out['work'], trace['work'])

    def test_validation_and_late_nonfinite_failure_counts(self):
        bad = []
        for u in (0.0, -1.0, 2.0, float('nan'), float('inf'), np.float32(.5), 1):
            data = fixture()
            data['u'] = u
            bad.append(data)
        data = fixture(); data['a0'] = data['a0'].astype(np.float32); bad.append(data)
        data = fixture(); data['old_w1'] = data['old_w1'].astype(np.float64); bad.append(data)
        data = fixture(); data['w'][:] = 0.; bad.append(data)
        data = fixture(2, (0, 1)); data['rows'][:] = [1, 1]; bad.append(data)
        data = fixture(2, (0, 1)); data['rows'][:] = [1, 0]; bad.append(data)
        data = fixture(); data['rows'][0] = -1; bad.append(data)
        bad.append(fixture(1, (0,), 44))
        data = fixture(); data['a0'] = np.zeros(769, dtype=np.float64); bad.append(data)
        for data in bad:
            trace = {}
            with self.subTest(u=data['u']), self.assertRaises(ValueError):
                audit_storage_gap(**data, trace=trace)
            self.assertEqual(trace['status'], 'failed')
            self.assertIs(trace['completed'], False)
            self.assertEqual(json.loads(json.dumps(trace, allow_nan=False)), trace)
        data = fixture(2, (1,))
        data['new_w1'][1, 1] = np.nan
        trace = {}
        with self.assertRaises(ValueError):
            audit_storage_gap(**data, trace=trace)
        self.assertEqual(trace['work']['body_entries_attempted'], 4)
        self.assertEqual(trace['work']['body_entries_completed'], 3)
        self.assertEqual(trace['work']['f32_values_attempted'], 7)
        self.assertEqual(trace['work']['f32_values_decoded'], 6)
        self.assertEqual(trace['work']['head_entries_attempted'], 0)

    def test_expected_proxy_binding_bit_cap_and_trace_reuse(self):
        data = fixture()
        for expected in (Q(1), Q(-1), Q(1, 1 << 16384), 0.0):
            trace = {}
            with self.assertRaises(ValueError):
                audit_storage_gap(**data, expected_proxy_sq=expected, trace=trace)
            self.assertEqual(trace['status'], 'failed')
            if expected == Q(1):
                self.assertEqual(trace['work']['body_entries_completed'], 1)
                self.assertEqual(trace['work']['head_entries_completed'], 1)
            if type(expected) is Q and expected.denominator.bit_length() > 16384:
                self.assertEqual(trace['error_type'], 'LimitError')
                self.assertGreater(trace['work']['maximum_integer_bits_observed'], 16384)
        trace = {'existing': True}
        with self.assertRaises(ValueError):
            audit_storage_gap(**data, trace=trace)
        self.assertEqual(trace, {'existing':True})


if __name__ == '__main__':
    unittest.main(verbosity=2)
