"""DRAFT, not executed: fixed train32 witness bounds for any four W1 rows.

All comparisons use the SAME full real-GELU parent graph, original X and exact
F32 parent words, nominal parent-centred budgets, and fixed current ACT charge.
Original masked-four anchors are reused; other parent anchors are enclosed once.
No optimizer, candidate, encoder, Torch/NumPy import or model-runtime call.
"""
from pathlib import Path
from fractions import Fraction
from math import isqrt
import argparse
import hashlib
import json
import os
import resource
import signal
import stat
import struct
import sys
import time
import traceback


BITS = 128
GRID_BITS = 12
GELU_L = Fraction(113, 100)
MASK = (0, 1, 2, 3)
HIDDEN = 768
OPTIONS = 7
ROWS = 32
F32_UNIT = 1 << 149
PRODUCT_UNIT = 1 << 298


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def unique(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            assert key not in result, 'DUPLICATE_KEY'
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def fj(value):
    value = Fraction(value)
    return {'numerator_hex': hex(value.numerator), 'denominator_hex': hex(value.denominator),
            'display_float': float(value)}


def fparse(value):
    return Fraction(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))


def ij(interval):
    return {'lower': fj(interval[0]), 'upper': fj(interval[1])}


def down(value):
    return Fraction((value.numerator << BITS) // value.denominator, 1 << BITS)


def up(value):
    numerator = value.numerator << BITS
    return Fraction(-((-numerator) // value.denominator), 1 << BITS)


def sqrt_interval(value):
    assert value >= 0
    numerator = value.numerator << (2 * BITS)
    denominator = value.denominator
    q = isqrt(numerator // denominator)
    assert q * q * denominator <= numerator < (q + 1) ** 2 * denominator
    exact = q * q * denominator == numerator
    return Fraction(q, 1 << BITS), Fraction(q if exact else q + 1, 1 << BITS)


def abs_upper(interval):
    return max(abs(interval[0]), abs(interval[1]))


def abs_lower(interval):
    if interval[0] <= 0 <= interval[1]:
        return Fraction(0)
    return min(abs(interval[0]), abs(interval[1]))


def scaled_interval(coefficient, interval):
    if coefficient >= 0:
        return coefficient * interval[0], coefficient * interval[1]
    return coefficient * interval[1], coefficient * interval[0]


def read_pin(path, expected, size=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert before.st_size <= 4 * 1024 ** 2
        with os.fdopen(os.dup(fd), 'rb') as stream:
            raw = stream.read(4 * 1024 ** 2 + 1)
        after = os.fstat(fd)
        assert all(getattr(before, key) == getattr(after, key) for key in
                   ('st_ino', 'st_dev', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
    finally:
        os.close(fd)
    assert len(raw) == before.st_size and sha(raw) == expected
    if size is not None:
        assert len(raw) == size
    return raw


def scaled_f32(raw):
    assert len(raw) % 4 == 0
    result = []
    for (word,) in struct.iter_unpack('<I', raw):
        exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
        assert exponent != 255, 'NONFINITE_F32'
        value = mantissa if exponent == 0 else ((1 << 23) | mantissa) << (exponent - 1)
        result.append(-value if word >> 31 else value)
    return result


def polynomial_add(left, right, sign=1):
    result = [0] * max(len(left), len(right))
    for i, value in enumerate(left):
        result[i] += value
    for i, value in enumerate(right):
        result[i] += sign * value
    while len(result) > 1 and result[-1] == 0:
        result.pop()
    return result


def polynomial_multiply(left, right):
    result = [0] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            result[i + j] += a * b
    return result


def polynomial_derivative(value):
    return [i * coefficient for i, coefficient in enumerate(value)][1:]


def constant_enclosures():
    # Exact check of 1+ell'-x*ell = 720/D^2 for the Mills lower function.
    numerator = [0, 33, 0, 14, 0, 1]
    denominator = [15, 0, 45, 0, 15, 0, 1]
    residual = polynomial_multiply(denominator, denominator)
    residual = polynomial_add(residual, polynomial_multiply(polynomial_derivative(numerator), denominator))
    residual = polynomial_add(residual, polynomial_multiply(numerator, polynomial_derivative(denominator)), -1)
    residual = polynomial_add(residual, [0] + polynomial_multiply(numerator, denominator), -1)
    assert residual == [720]

    def atan_interval(inverse):
        x = Fraction(1, inverse)
        total = sum(((-1) ** k) * x ** (2 * k + 1) / (2 * k + 1) for k in range(32))
        return total, total + x ** 65 / 65

    five, two39 = atan_interval(5), atan_interval(239)
    pi_interval = (16 * five[0] - 4 * two39[1], 16 * five[1] - 4 * two39[0])
    assert Fraction(157, 50) < pi_interval[0] < pi_interval[1] < Fraction(22, 7)
    e_lower = Fraction(1957, 720)  # sum_{k=0}^6 1/k! < e.
    assert Fraction(10800, 173 * 13) ** 2 < e_lower ** 2 * Fraction(157, 50)
    assert 2 * pi_interval[0] > Fraction(12, 5) ** 2
    assert Fraction(8, 3) ** 8 * Fraction(12, 5) > 4096
    # These inequalities prove |g'|<113/100 and phi(4)<1/4096.
    c_lower = 1 / sqrt_interval(2 * pi_interval[1])[1]
    c_upper = 1 / sqrt_interval(2 * pi_interval[0])[0]
    return {'pi': pi_interval, 'normal_density_coefficient': (c_lower, c_upper),
            'mills_polynomial_identity': residual, 'GELU_L': GELU_L}


class GeluEnclosure:
    def __init__(self, constants, counts):
        self.coefficient = constants['normal_density_coefficient']
        self.cache = {}
        self.counts = counts

    def grid(self, index):
        if index in self.cache:
            return self.cache[index]
        assert 0 <= index < (4 << GRID_BITS)
        q = Fraction(index, 1 << GRID_BITS)
        if index == 0:
            interval = (Fraction(0), Fraction(0))
        else:
            exponential_term = Fraction(1)
            integral = Fraction(0)
            even = None
            for k in range(34):
                integral += q * exponential_term / (2 * k + 1)
                if k == 32:
                    even = integral
                exponential_term *= -q * q / (2 * (k + 1))
            odd = integral
            # Taylor's remainder sign applies to exp(-u) for all u>=0.
            assert 0 <= odd <= even
            lower = q * (Fraction(1, 2) + self.coefficient[0] * odd)
            upper = q * (Fraction(1, 2) + self.coefficient[1] * even)
            interval = down(lower), up(upper)
        self.cache[index] = interval
        self.counts['distinct_GELU_grid_knots'] += 1
        return interval

    def enclose(self, value):
        self.counts['analytic_scalar_GELU_enclosures'] += 1
        if value >= 4:
            self.counts['GELU_tail_enclosures'] += 1
            return value - Fraction(1, 4096), value
        if value <= -4:
            self.counts['GELU_tail_enclosures'] += 1
            return -Fraction(1, 4096), Fraction(0)
        magnitude = abs(value)
        index = (magnitude.numerator << GRID_BITS) // magnitude.denominator
        q = Fraction(index, 1 << GRID_BITS)
        low, high = self.grid(index)
        if value < 0:
            low, high = low - q, high - q  # g(-q)=g(q)-q.
        error = GELU_L * (magnitude - q)
        return down(low - error), up(high + error)


def parse_interval(value):
    interval = fparse(value['lower']), fparse(value['upper'])
    assert interval[0] <= interval[1]
    return interval


def is_excluded(upper, competitor, target):
    return upper < 0 or (upper == 0 and competitor < target)


def write_anchor(stream, digest, z, interval, counts):
    # Fixed record: signed little endian z*2^298 in 72 bytes, then each
    # outward GELU endpoint*2^128 in 50 bytes. No floating serialization.
    z_scaled = z * PRODUCT_UNIT
    low_scaled, high_scaled = interval[0] * (1 << BITS), interval[1] * (1 << BITS)
    assert z_scaled.denominator == low_scaled.denominator == high_scaled.denominator == 1
    record = (z_scaled.numerator.to_bytes(72, 'little', signed=True)
              + low_scaled.numerator.to_bytes(50, 'little', signed=True)
              + high_scaled.numerator.to_bytes(50, 'little', signed=True))
    assert len(record) == 172
    assert stream.write(record) == len(record)
    digest.update(record)
    counts['stored_parent_anchor_records'] += 1


def analyze(p, counts, evidence, out):
    root = Path(p['input_root'])
    raw_manifest = read_pin(root / 'INPUT_MANIFEST.json', p['input_manifest_sha256'])
    manifest = unique(raw_manifest)
    assert manifest['schema'] == 'hepta-pocket-original-train32-joint-bound-inputs-v1'
    assert manifest['status'] == 'BYTE_COPY_COMPLETE_NO_NEURON_EVALUATION'
    assert manifest['epoch'] == 'ORIGINAL_CAPTURE_AND_R7_STORED_EFFECTIVE_WORDS'
    assert manifest['shape'] == [32, 7, 768] and manifest['editable_W1_rows'] == list(MASK)
    files = {}
    for item in manifest['files']:
        relative = Path(item['path'])
        assert not relative.is_absolute() and '..' not in relative.parts and item['path'] not in files
        files[item['path']] = read_pin(root / relative, item['sha256'], item['bytes'])
        counts['verified_input_files'] += 1
        counts['verified_input_bytes'] += len(files[item['path']])
    assert counts['verified_input_files'] == p['input_files']
    assert counts['verified_input_bytes'] == p['input_bytes']
    assert sha(files['EXACT_IDEAL_BUDGET.original.json']) == p['old_budget_sha256']
    assert sha(files['NOOP_RESULT.original.json']) == p['old_noop_sha256']
    prior_raw = {}
    for item in p['prior_event_files']:
        name = item['name']
        assert name not in prior_raw and Path(name).name == name
        prior_raw[name] = read_pin(Path(p['prior_event_root']) / name, item['sha256'], item['bytes'])
        counts['verified_prior_files'] += 1
        counts['verified_prior_bytes'] += len(prior_raw[name])
    assert counts['verified_prior_files'] == p['prior_files']
    assert counts['verified_prior_bytes'] == p['prior_bytes']
    old = unique(prior_raw['DETAILED_BOUNDS.original.json'])
    old_result = unique(prior_raw['RESULT.original.json'])
    old_protocol = unique(prior_raw['PROTOCOL_FROZEN.original.json'])
    selection = unique(prior_raw['PRIOR_WITNESS_SELECTION.json'])
    assert old_protocol['source_sha256'] == sha(prior_raw['joint_upper_bound.original.py'])
    assert old_result['source_sha256'] == old_protocol['source_sha256']
    assert old_result['protocol_sha256'] == sha(prior_raw['PROTOCOL_FROZEN.original.json'])
    assert old_protocol['input_manifest_sha256'] == p['input_manifest_sha256']
    assert old_result['status'] == 'JOINT_IDEAL_UPPER_BOUNDS_COMPLETE'
    assert old_result['excluded_rows'] == [i for i in range(ROWS) if i != 7]
    assert selection['prior_detailed_sha256'] == sha(prior_raw['DETAILED_BOUNDS.original.json'])
    assert selection['excluded_originally_correct_rows'] == [7]
    witnesses = selection['witnesses']
    assert len(witnesses) == 31 and [r['row'] for r in witnesses] == [i for i in range(ROWS) if i != 7]
    assert len(old['rows']) == ROWS
    old_budget = unique(files['EXACT_IDEAL_BUDGET.original.json'])
    old_noop = unique(files['NOOP_RESULT.original.json'])
    correct = old_noop['train32_metrics']['per_row_correct']
    assert len(correct) == ROWS and [i for i, value in enumerate(correct) if value] == [7]

    norms, deltas, A_parent, w_parent = {}, {}, [], []
    for name, size in [('scorer.1', 768 * 768), ('scorer.3', 768), ('act_head.2', 512)]:
        parent = scaled_f32(files['parent/' + name + '.f32le'])
        current = scaled_f32(files['latest/' + name + '.f32le'])
        assert len(parent) == len(current) == size
        norms[name] = Fraction(sum(x * x for x in parent), PRODUCT_UNIT)
        deltas[name] = Fraction(sum((x - y) ** 2 for x, y in zip(parent, current)), PRODUCT_UNIT)
        assert norms[name] == fparse(old_budget['parent_squared'][name])
        assert deltas[name] == fparse(old_budget['latest_delta_squared'][name])
        assert norms[name] == fparse(old['budgets']['parent_squared'][name])
        assert deltas[name] == fparse(old['budgets']['latest_delta_squared'][name])
        assert deltas[name] <= norms[name] / 40000
        if name == 'scorer.1':
            outside = 4 * HIDDEN * 4
            assert files['parent/' + name + '.f32le'][outside:] == files['latest/' + name + '.f32le'][outside:]
            A_parent = [parent[i * HIDDEN:(i + 1) * HIDDEN] for i in range(HIDDEN)]
        elif name == 'scorer.3':
            w_parent = parent
        counts['full_layer_budget_checks'] += 1
        del parent, current
    assert sum(deltas.values()) <= sum(norms.values()) / 160000
    r1_squared, r3_squared = norms['scorer.1'] / 40000, norms['scorer.3'] / 40000
    G = sum(norms.values()) / 160000 - deltas['act_head.2']
    assert G > 0 and deltas['scorer.1'] + deltas['scorer.3'] <= G
    assert r1_squared == fparse(old['budgets']['W1_radius_squared'])
    assert r3_squared == fparse(old['budgets']['W3_radius_squared'])
    assert G == fparse(old['budgets']['joint_remaining_squared_after_current_ACT'])
    cap_squared = min(r3_squared, G)
    right = sqrt_interval(cap_squared)[1]
    bins = []
    for k in range(64):
        low, high = right * k / 64, right * (k + 1) / 64
        if low * low > cap_squared:
            continue
        w1_upper = sqrt_interval(min(r1_squared, G - low * low))[1]
        bins.append((k, low, high, w1_upper))
    assert len(bins) == len(old['budgets']['t_bins'])
    for (k, low, high, w1_upper), previous in zip(bins, old['budgets']['t_bins']):
        assert (k, low, high, w1_upper) == (previous['index'], fparse(previous['low']),
                                         fparse(previous['high']), fparse(previous['W1_norm_upper']))
    ordered = sorted(range(HIDDEN), key=lambda i: (-w_parent[i] ** 2, i))
    prefix_squared = [Fraction(0)]
    for i in ordered:
        prefix_squared.append(prefix_squared[-1] + Fraction(w_parent[i] ** 2, PRODUCT_UNIT))
    assert prefix_squared[-1] == norms['scorer.3']
    support_squared = {'fixed_rows_0_3': Fraction(sum(w_parent[i] ** 2 for i in MASK), PRODUCT_UNIT),
                       'any_at_most_four_rows': prefix_squared[4],
                       'all_768_rows_relaxation': prefix_squared[-1]}
    support_upper = {name: sqrt_interval(value)[1] for name, value in support_squared.items()}
    assert support_upper['fixed_rows_0_3'] <= support_upper['any_at_most_four_rows'] <= support_upper['all_768_rows_relaxation']
    bias = scaled_f32(files['bias_scorer.1.f32le'])
    assert len(bias) == HIDDEN
    constants = constant_enclosures()
    gelu = GeluEnclosure(constants, counts)
    evidence['constants'] = {'pi': ij(constants['pi']),
                             'normal_density_coefficient': ij(constants['normal_density_coefficient']),
                             'GELU_L': fj(GELU_L), 'grid_bits': GRID_BITS, 'sqrt_fractional_bits': BITS}
    evidence['budgets'] = {'parent_squared': {name: fj(value) for name, value in norms.items()},
                           'current_delta_squared': {name: fj(value) for name, value in deltas.items()},
                           'W1_radius_squared': fj(r1_squared), 'W3_radius_squared': fj(r3_squared),
                           'joint_remaining_squared_after_fixed_current_ACT': fj(G),
                           'support_W3_squared': {name: fj(value) for name, value in support_squared.items()},
                           'support_W3_norm_upper': {name: fj(value) for name, value in support_upper.items()},
                           'parent_W3_descending_squared_word_order': ordered,
                           'top_four_word_indices_are_bound_relaxation_not_a_candidate': ordered[:4],
                           'prefix_squared_norm': [fj(value) for value in prefix_squared],
                           'same_64_bins_as_prior_event': old['budgets']['t_bins']}
    rows = unique(files['ROW_INDEX.json'])
    assert len(rows) == ROWS
    for key, length in [('X', ROWS * OPTIONS * HIDDEN * 4), ('H', ROWS * OPTIONS * HIDDEN * 4),
                        ('PRICE_logits', ROWS * OPTIONS * 4)]:
        assert len(files['train32_' + key + '.f32le']) == length
    excluded = {name: [] for name in support_upper}
    max_anchor_error = Fraction(0)
    max_outside_original_four_error = Fraction(0)
    max_full_minus_partial_margin_change = Fraction(0)
    anchor_path = out / 'PARENT_ANCHORS.private.bin'
    anchor_digest = hashlib.sha256()
    with anchor_path.open('xb') as anchor_stream:
        for selected in witnesses:
            i, y, j = selected['row'], selected['target'], selected['witness_competitor']
            row, previous = rows[i], old['rows'][i]
            assert not correct[i] and previous['original_unmerged_baseline_correct'] is False
            assert row['index'] == previous['row'] == i and row['kind'] == 'PRICE'
            assert row['legal_options'] == list(range(OPTIONS)) and 0 <= y < OPTIONS and 0 <= j < OPTIONS and j != y
            assert row['target_class'] == previous['target'] == y
            assert row['row_id'] == previous['row_id'] == selected['row_id']
            assert row['input_id'] == previous['input_id'] == selected['input_id']
            assert previous['witness_competitor'] == j
            old_pairs = previous['pairs']
            saved_witness = min((x for x in old_pairs if x['strictly_excluded'] or x['tie_only_excluded']),
                                key=lambda x: fparse(x['joint_margin_upper']))
            assert saved_witness['competitor'] == j
            old_pair = next(x for x in old_pairs if x['competitor'] == j)
            receipt_bytes = files[f'receipts/{i:03d}_receipt.json']
            assert sha(receipt_bytes) == row['receipt_sha256']
            receipt = unique(receipt_bytes)
            assert receipt['row_id'] == row['row_id'] and receipt['input_id'] == row['input_id']
            assert receipt['target_class'] == y
            # Complete original row bytes are bound; only the TWO frozen options
            # are decoded for analytic anchors. No extra option/competitor search.
            raw_rows = {}
            for key in ('X', 'H'):
                rec = row[key]
                raw_rows[key] = files['train32_' + key + '.f32le'][rec['offset']:rec['offset'] + rec['bytes']]
                assert sha(raw_rows[key]) == rec['sha256']
            X, H, intervals, option_records = {}, {}, {}, []
            for option in (y, j):
                start, end = option * HIDDEN * 4, (option + 1) * HIDDEN * 4
                X[option] = scaled_f32(raw_rows['X'][start:end])
                H[option] = scaled_f32(raw_rows['H'][start:end])
                saved_option = previous['anchors'][option]
                assert saved_option['option'] == option
                old_anchors = saved_option['parent']
                assert [v['coordinate'] for v in old_anchors] == list(MASK)
                intervals[option] = []
                error_squared_low = error_squared_high = outside_error_squared_high = Fraction(0)
                offset = counts['stored_parent_anchor_records'] * 172
                for coordinate in range(HIDDEN):
                    if coordinate in MASK:
                        value = old_anchors[coordinate]
                        z = fparse(value['preactivation'])
                        interval = parse_interval(value['GELU'])
                        counts['reused_prior_parent_anchor_intervals'] += 1
                    else:
                        z = Fraction(sum(a * x for a, x in zip(A_parent[coordinate], X[option]))
                                     + bias[coordinate] * F32_UNIT, PRODUCT_UNIT)
                        interval = gelu.enclose(z)
                        counts['analytic_preactivation_dots'] += 1
                        counts['analytic_preactivation_scalar_products'] += HIDDEN
                    interval = down(interval[0]), up(interval[1])
                    intervals[option].append(interval)
                    write_anchor(anchor_stream, anchor_digest, z, interval, counts)
                    residual = (Fraction(H[option][coordinate], F32_UNIT) - interval[1],
                                Fraction(H[option][coordinate], F32_UNIT) - interval[0])
                    error_squared_low += abs_lower(residual) ** 2
                    error_squared_high += abs_upper(residual) ** 2
                    if coordinate not in MASK:
                        outside_error_squared_high += abs_upper(residual) ** 2
                lo_error = sqrt_interval(error_squared_low)[0]
                hi_error = sqrt_interval(error_squared_high)[1]
                outside_error = sqrt_interval(outside_error_squared_high)[1]
                max_anchor_error = max(max_anchor_error, hi_error)
                max_outside_original_four_error = max(max_outside_original_four_error, outside_error)
                option_records.append({'option': option, 'anchor_binary_offset': offset,
                                       'anchor_records': HIDDEN, 'anchor_binary_bytes': HIDDEN * 172,
                                       'capture_current_H_minus_ideal_parent_norm': ij((lo_error, hi_error)),
                                       'outside_original_mask_capture_minus_ideal_parent_norm_upper': fj(outside_error),
                                       'scope': 'Fixed point discrepancy. Inside original mask includes parameter changes. No uniform future numerical error claim.'})
            margin_low = margin_high = norm_squared_upper = Fraction(0)
            correction_low = correction_high = outside_correction_low = outside_correction_high = Fraction(0)
            for coordinate in range(HIDDEN):
                dp = (intervals[y][coordinate][0] - intervals[j][coordinate][1],
                      intervals[y][coordinate][1] - intervals[j][coordinate][0])
                coefficient = Fraction(w_parent[coordinate], F32_UNIT)
                weighted = scaled_interval(coefficient, dp)
                margin_low += weighted[0]
                margin_high += weighted[1]
                norm_squared_upper += abs_upper(dp) ** 2
                captured = Fraction(H[y][coordinate] - H[j][coordinate], F32_UNIT)
                correction = scaled_interval(coefficient, (dp[0] - captured, dp[1] - captured))
                correction_low += correction[0]
                correction_high += correction[1]
                if coordinate not in MASK:
                    outside_correction_low += correction[0]
                    outside_correction_high += correction[1]
            d_upper = sqrt_interval(norm_squared_upper)[1]
            c_squared = Fraction(max(sum((a + b) ** 2 for a, b in zip(X[y], X[j])),
                                    sum((a - b) ** 2 for a, b in zip(X[y], X[j]))), PRODUCT_UNIT)
            assert c_squared == fparse(old_pair['X_pair_C_squared'])
            c_upper = fparse(old_pair['X_pair_C_upper'])
            assert c_upper >= 0 and c_upper ** 2 >= c_squared
            counts['reused_X_pair_C_coefficients'] += 1
            max_full_minus_partial_margin_change = max(max_full_minus_partial_margin_change,
                                                       abs_upper((outside_correction_low, outside_correction_high)))
            profile_results, per_bin_thresholds = {}, []
            for name, a_upper in support_upper.items():
                values = []
                for k, low, high, w1_upper in bins:
                    bound = margin_high + high * d_upper + GELU_L * c_upper * (a_upper + high) * w1_upper
                    values.append((k, bound))
                    counts['fixed_bin_upper_bound_evaluations'] += 1
                maximizing_bin, upper = max(values, key=lambda item: item[1])
                decision = is_excluded(upper, j, y)
                if decision:
                    excluded[name].append(i)
                profile_results[name] = {'joint_margin_upper': fj(upper), 'maximizing_fixed_bin': maximizing_bin,
                                         'strictly_excluded': upper < 0,
                                         'tie_only_excluded': upper == 0 and j < y,
                                         'top1_necessary_condition_failed': decision}
                counts['profile_pair_upper_bounds'] += 1
            ordered_uppers = [fparse(profile_results[name]['joint_margin_upper']) for name in support_upper]
            assert ordered_uppers[0] <= ordered_uppers[1] <= ordered_uppers[2]
            for k, low, high, w1_upper in bins:
                base = margin_high + high * d_upper
                B = GELU_L * c_upper * w1_upper
                if B == 0:
                    threshold = None if base < 0 else Fraction(0)
                    meaning = 'EMPTY_BY_NEGATIVE_UPPER' if base < 0 else 'NO_SUPPORT_RESTRICTION'
                else:
                    assert B > 0
                    threshold = max(Fraction(0), -base / B - high)
                    meaning = 'NECESSARY_SUPPORT_MASS_LOWER_BOUND'
                per_bin_thresholds.append({'bin': k, 'base_upper': fj(base), 'B_upper': fj(B),
                                           'support_norm_lower': fj(threshold) if threshold is not None else None,
                                           'meaning': meaning})
            finite = [fparse(v['support_norm_lower']) for v in per_bin_thresholds if v['support_norm_lower'] is not None]
            threshold = min(finite) if finite else None
            minimum_k = (next((k for k, value in enumerate(prefix_squared) if value >= threshold ** 2), None)
                         if threshold is not None else None)
            if threshold is None:
                assert all(fparse(v['joint_margin_upper']) < 0 for v in profile_results.values())
            # The exact squared-support comparison can be stronger than the
            # displayed U using a rounded-UP square root. Keep it as its own
            # necessary-condition result rather than asserting rounded-U agrees.
            mass_excluded_up_to_four = threshold is None or prefix_squared[4] < threshold ** 2
            mass_excluded_all_rows = threshold is None or prefix_squared[-1] < threshold ** 2
            evidence['rows'].append({'row': i, 'row_id': row['row_id'], 'input_id': row['input_id'],
                                      'target': y, 'preselected_competitor': j,
                                      'options': option_records,
                                      'full_ideal_parent_margin': ij((margin_low, margin_high)),
                                      'full_ideal_parent_hidden_difference_norm_upper': fj(d_upper),
                                      'X_pair_C_squared': fj(c_squared), 'X_pair_C_upper_reused': fj(c_upper),
                                      'full_parent_minus_captured_current_margin': ij((correction_low, correction_high)),
                                      'full_parent_minus_old_partial_parent_margin': ij((outside_correction_low, outside_correction_high)),
                                      'old_partial_family_saved_upper_reference_only': old_pair['joint_margin_upper'],
                                      'old_partial_and_new_full_graph_are_not_identical': True,
                                      'same_full_ideal_graph_profile_results': profile_results,
                                      'necessary_support_norm_lower': fj(threshold) if threshold is not None else None,
                                      'minimum_row_count_not_excluded_by_support_mass': minimum_k,
                                      'all_bins_excluded_independently_of_support': threshold is None,
                                      'any_four_excluded_by_exact_support_mass': mass_excluded_up_to_four,
                                      'all_rows_excluded_by_exact_support_mass': mass_excluded_all_rows,
                                      'support_threshold_bins': per_bin_thresholds,
                                      'support_lower_bound_is_not_a_feasible_support_or_candidate': True})
            counts['completed_witness_rows'] += 1
        anchor_stream.flush()
        os.fsync(anchor_stream.fileno())
    assert counts['completed_witness_rows'] == 31
    assert counts['stored_parent_anchor_records'] == 47616
    assert counts['reused_prior_parent_anchor_intervals'] == 248
    assert counts['analytic_preactivation_dots'] == counts['analytic_scalar_GELU_enclosures'] == 47368
    assert counts['analytic_preactivation_scalar_products'] == 36378624
    assert counts['profile_pair_upper_bounds'] == 93
    assert counts['fixed_bin_upper_bound_evaluations'] == 93 * len(bins)
    assert anchor_path.stat().st_size == 8189952 < p['budgets']['per_file_size_limit_bytes']
    assert 'numpy' not in sys.modules and 'torch' not in sys.modules
    evidence['anchor_binary'] = {'path': anchor_path.name, 'bytes': anchor_path.stat().st_size,
                                 'sha256': anchor_digest.hexdigest(), 'record_bytes': 172,
                                 'layout': ['signed LE 72 bytes z times 2^298',
                                            'signed LE 50 bytes GELU lower times 2^128',
                                            'signed LE 50 bytes GELU upper times 2^128'],
                                 'record_order': 'frozen witness row order, target then competitor, coordinate 0..767',
                                 'original_mask_anchor_intervals_reused': 248}
    return {'status': 'ANY_FOUR_FULL_IDEAL_UPPER_BOUNDS_COMPLETE',
            'excluded_wrong_rows': excluded,
            'unresolved_wrong_rows': {name: [v['row'] for v in witnesses if v['row'] not in values]
                                      for name, values in excluded.items()},
            'top1_count_upper_on_original_train32': {name: ROWS - len(values) for name, values in excluded.items()},
            'originally_correct_row_7_not_evaluated': True,
            'max_fixed_point_capture_current_H_minus_full_ideal_parent_norm_upper': fj(max_anchor_error),
            'max_outside_original_four_capture_minus_ideal_parent_norm_upper': fj(max_outside_original_four_error),
            'max_full_parent_minus_old_partial_margin_absolute_upper': fj(max_full_minus_partial_margin_change),
            'actual_F32_uniform_error_bound_established': False,
            'floating_admission_outer_bound_established': False,
            'positive_upper_bound_implies_feasible_candidate': False,
            'original_552_FAILURE_unchanged': True, 'candidate_created': False,
            'scope': p['claim_scope']}


def main():
    parser = argparse.ArgumentParser()
    for name in ('protocol', 'protocol-sha', 'source-sha', 'out'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    p = unique(read_pin(args.protocol, args.protocol_sha))
    assert p['status'] == 'FROZEN_APPROVED_ONCE'
    assert sha(Path(__file__).read_bytes()) == args.source_sha == p['source_sha256']
    assert p['fixed_algorithm'] == {'grid_bits': GRID_BITS, 'sqrt_fractional_bits': BITS,
                                    'GELU_L_numerator': 113, 'GELU_L_denominator': 100,
                                    'Taylor_even_degree': 32, 'Taylor_odd_degree': 33,
                                    'Machin_atan_terms': 32, 't_radius_bins': 64,
                                    'original_mask_for_reused_anchors': list(MASK),
                                    'training_rows': ROWS, 'selected_wrong_rows': 31,
                                    'options_per_selected_row': 2, 'full_parent_hidden_width': HIDDEN,
                                    'support_profiles': ['fixed_rows_0_3', 'any_at_most_four_rows', 'all_768_rows_relaxation']}
    limits = p['budgets']
    assert limits['address_space_limit_bytes'] == limits['memory_max_bytes'] == 512 * 1024 ** 2
    assert limits['per_file_size_limit_bytes'] == limits['result_bytes'] == 8 * 1024 ** 2
    assert limits['aggregate_output_bytes'] == 25 * 1024 ** 2
    assert limits['open_file_limit'] == 64 and limits['cpu_seconds'] == 60 and limits['wall_seconds'] == 90
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 ** 2,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    assert len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15
    def alarm(signum, frame):
        raise TimeoutError('FROZEN_WALL_LIMIT')
    signal.signal(signal.SIGALRM, alarm)
    guard_started = time.monotonic()
    signal.alarm(90)
    out = Path(args.out)
    assert str(out) == p['output_directory']
    out.mkdir(mode=0o700, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    counts = dict.fromkeys(('verified_input_files', 'verified_input_bytes', 'verified_prior_files', 'verified_prior_bytes',
                            'full_layer_budget_checks', 'analytic_preactivation_dots',
                            'analytic_preactivation_scalar_products', 'analytic_scalar_GELU_enclosures',
                            'distinct_GELU_grid_knots', 'GELU_tail_enclosures', 'reused_prior_parent_anchor_intervals',
                            'reused_X_pair_C_coefficients', 'stored_parent_anchor_records',
                            'profile_pair_upper_bounds', 'fixed_bin_upper_bound_evaluations',
                            'completed_witness_rows', 'new_candidate', 'new_fit', 'new_SVD', 'new_encoder',
                            'new_model_runtime_forward', 'historical480_tensor_reads', 'failed552_output_reads'), 0)
    evidence = {'rows': []}
    result = {'status': 'FAILED_BEFORE_COMPLETE'}
    try:
        result = analyze(p, counts, evidence, out)
    except Exception as error:
        result = {'status': 'FAILED_BOUND_EVENT', 'error_type': type(error).__name__, 'error': str(error)}
        traceback.print_exc()
    finally:
        result.update(counts=counts, cpu_seconds=time.process_time() - cpu,
                      wall_seconds=time.monotonic() - started,
                      cost_scope='INPUT_VERIFICATION_ANALYTIC_BOUNDS_AND_ANCHOR_BINARY_WRITING_BEFORE_FINAL_JSON_SERIALIZATION; durable metadata covers the outer event',
                      maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      runtime={'python': sys.version, 'executable': sys.executable,
                               'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.nice(0),
                               'resource_limits': {'AS': resource.getrlimit(resource.RLIMIT_AS),
                                                   'FSIZE': resource.getrlimit(resource.RLIMIT_FSIZE),
                                                   'NOFILE': resource.getrlimit(resource.RLIMIT_NOFILE),
                                                   'CPU': resource.getrlimit(resource.RLIMIT_CPU)},
                               'numpy_imported': 'numpy' in sys.modules, 'torch_imported': 'torch' in sys.modules},
                      source_sha256=args.source_sha, protocol_sha256=args.protocol_sha,
                      input_manifest_sha256=p['input_manifest_sha256'],
                      event_completion_requires_terminal_observation_and_durable_exit_zero=True)
        records = []
        anchor = out / 'PARENT_ANCHORS.private.bin'
        if anchor.exists():
            raw = anchor.read_bytes()
            records.append({'path': anchor.name, 'bytes': len(raw), 'sha256': sha(raw),
                            'complete': result['status'] == 'ANY_FOUR_FULL_IDEAL_UPPER_BOUNDS_COMPLETE'})
            del raw
        for name, value in [('RESULT.json', result), ('DETAILED_BOUNDS.private.json', evidence)]:
            raw = jb(value)
            assert len(raw) <= limits['result_bytes']
            with (out / name).open('xb') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            records.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw)})
        manifest_raw = jb(records)
        aggregate_bytes = sum(record['bytes'] for record in records) + len(manifest_raw)
        assert len(manifest_raw) <= 64 * 1024 and aggregate_bytes <= limits['aggregate_output_bytes']
        with (out / 'OUTPUT_MANIFEST.json').open('xb') as stream:
            stream.write(manifest_raw)
            stream.flush()
            os.fsync(stream.fileno())
        # The 90-second watchdog remains active through all artifact writes and
        # stdout flush. This snapshot is after artifact fsync, before printing
        # the terminal observation; outer durable metadata still supplies exit.
        terminal = {'schema': 'post-artifact-fsync-terminal-observation-v1',
                    'guarded_wall_seconds': time.monotonic() - guard_started,
                    'analysis_and_finalization_cpu_seconds': time.process_time() - cpu,
                    'analysis_and_finalization_wall_seconds': time.monotonic() - started,
                    'maxrss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    'aggregate_artifact_bytes': aggregate_bytes,
                    'output_manifest_sha256': sha(manifest_raw),
                    'watchdog_active_until_after_this_stdout_flush': True,
                    'scope': 'After all artifact fsync, before terminal stdout flush and interpreter teardown; durable exit/status remains required.'}
        assert terminal['guarded_wall_seconds'] <= 90
        print(json.dumps({'result': result, 'terminal_observation': terminal}, sort_keys=True), flush=True)
        signal.alarm(0)
    return 0 if result['status'] == 'ANY_FOUR_FULL_IDEAL_UPPER_BOUNDS_COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())

