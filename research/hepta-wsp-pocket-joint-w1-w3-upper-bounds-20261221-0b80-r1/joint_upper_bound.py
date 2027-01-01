"""Fixed train32, four editable W1 rows plus W3: rigorous ideal upper bounds.

The partially evaluated family keeps ORIGINAL captured H outside rows 0..3,
and uses real GELU(A x+b) inside those rows. It is deliberately not an assertion
about every floating norm_report admission or every unmerged F32 LoRA graph.

No candidate, optimizer, Torch/NumPy import, encoder or model-runtime call.
The 1,792 scalar analytic neuron enclosures are counted explicitly.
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


def analyze(p, counts, evidence):
    root = Path(p['input_root'])
    raw_manifest = read_pin(root / 'INPUT_MANIFEST.json', p['input_manifest_sha256'])
    manifest = unique(raw_manifest)
    assert manifest['schema'] == 'hepta-pocket-original-train32-joint-bound-inputs-v1'
    assert manifest['status'] == 'BYTE_COPY_COMPLETE_NO_NEURON_EVALUATION'
    assert manifest['epoch'] == 'ORIGINAL_CAPTURE_AND_R7_STORED_EFFECTIVE_WORDS'
    assert manifest['shape'] == [32, 7, 768] and manifest['editable_W1_rows'] == list(MASK)
    files = {}
    for record in manifest['files']:
        relative = Path(record['path'])
        assert not relative.is_absolute() and '..' not in relative.parts and record['path'] not in files
        files[record['path']] = read_pin(root / relative, record['sha256'], record['bytes'])
        counts['verified_input_files'] += 1
        counts['verified_input_bytes'] += len(files[record['path']])
    assert counts['verified_input_files'] == p['input_files']
    assert counts['verified_input_bytes'] == p['input_bytes']
    assert sha(files['EXACT_IDEAL_BUDGET.original.json']) == p['old_budget_sha256']
    assert sha(files['NOOP_RESULT.original.json']) == p['old_noop_sha256']
    old_budget = unique(files['EXACT_IDEAL_BUDGET.original.json'])
    old_noop = unique(files['NOOP_RESULT.original.json'])
    old_correct = old_noop['train32_metrics']['per_row_correct']
    assert len(old_correct) == ROWS and [i for i, correct in enumerate(old_correct) if correct] == [7]

    norms, deltas, W1, W3 = {}, {}, {}, {}
    for name, count in [('scorer.1', 768 * 768), ('scorer.3', 768), ('act_head.2', 512)]:
        parent = scaled_f32(files['parent/' + name + '.f32le'])
        latest = scaled_f32(files['latest/' + name + '.f32le'])
        assert len(parent) == len(latest) == count
        norms[name] = Fraction(sum(value * value for value in parent), PRODUCT_UNIT)
        deltas[name] = Fraction(sum((a - b) ** 2 for a, b in zip(parent, latest)), PRODUCT_UNIT)
        assert norms[name] == fparse(old_budget['parent_squared'][name])
        assert deltas[name] == fparse(old_budget['latest_delta_squared'][name])
        assert deltas[name] <= norms[name] / 40000
        if name == 'scorer.1':
            offset = 4 * HIDDEN * 4
            assert files['parent/' + name + '.f32le'][offset:] == files['latest/' + name + '.f32le'][offset:]
            W1 = {'parent': [parent[k * HIDDEN:(k + 1) * HIDDEN] for k in MASK],
                  'latest': [latest[k * HIDDEN:(k + 1) * HIDDEN] for k in MASK]}
        elif name == 'scorer.3':
            W3 = {'parent': parent, 'latest': latest}
        counts['full_layer_budget_checks'] += 1
        del parent, latest
    assert sum(deltas.values()) <= sum(norms.values()) / 160000
    r1_squared = norms['scorer.1'] / 40000
    r3_squared = norms['scorer.3'] / 40000
    global_squared = sum(norms.values()) / 160000 - deltas['act_head.2']
    assert global_squared > 0
    assert deltas['scorer.1'] + deltas['scorer.3'] <= global_squared
    cap_squared = min(r3_squared, global_squared)
    right = sqrt_interval(cap_squared)[1]
    bins = []
    for k in range(64):
        low, high = right * k / 64, right * (k + 1) / 64
        if low * low > cap_squared:
            continue
        w1_bound = sqrt_interval(min(r1_squared, global_squared - low * low))[1]
        bins.append((k, low, high, w1_bound))
    assert bins and bins[0][1] == 0 and bins[-1][2] >= right
    wp, wc = W3['parent'], W3['latest']
    masked_wp_norm = sqrt_interval(Fraction(sum(wp[k] ** 2 for k in MASK), PRODUCT_UNIT))[1]
    masked_wc_norm = sqrt_interval(Fraction(sum(wc[k] ** 2 for k in MASK), PRODUCT_UNIT))[1]
    runtime_eta_coefficient = masked_wp_norm + sqrt_interval(r3_squared)[1]
    bias = scaled_f32(files['bias_scorer.1.f32le'])
    assert len(bias) == HIDDEN and len(files['bias_scorer.3.f32le']) == 4
    constants = constant_enclosures()
    gelu = GeluEnclosure(constants, counts)
    evidence['constants'] = {'pi': ij(constants['pi']),
                             'normal_density_coefficient': ij(constants['normal_density_coefficient']),
                             'GELU_L': fj(GELU_L), 'mills_polynomial_identity': [720],
                             'grid_bits': GRID_BITS, 'sqrt_fractional_bits': BITS}
    evidence['budgets'] = {'parent_squared': {key: fj(value) for key, value in norms.items()},
                           'latest_delta_squared': {key: fj(value) for key, value in deltas.items()},
                           'W1_radius_squared': fj(r1_squared), 'W3_radius_squared': fj(r3_squared),
                           'joint_remaining_squared_after_current_ACT': fj(global_squared),
                           'parent_masked_W3_norm_upper': fj(masked_wp_norm),
                           'runtime_hidden_error_coefficient_upper': fj(runtime_eta_coefficient),
                           'latest_inside_nominal_joint_family_budget': True,
                           'all_W1_words_outside_mask_equal': True,
                           't_bins': [{'index': k, 'low': fj(low), 'high': fj(high),
                                       'W1_norm_upper': fj(bound)} for k, low, high, bound in bins]}
    rows = unique(files['ROW_INDEX.json'])
    assert len(rows) == ROWS
    for key, length in [('X', ROWS * OPTIONS * HIDDEN * 4),
                        ('H', ROWS * OPTIONS * HIDDEN * 4), ('PRICE_logits', ROWS * OPTIONS * 4)]:
        assert len(files['train32_' + key + '.f32le']) == length
    excluded, unresolved = [], []
    max_current_anchor = Fraction(0)
    max_current_margin_residual = Fraction(0)
    for i, row in enumerate(rows):
        assert row['index'] == i and row['kind'] == 'PRICE' and row['legal_options'] == list(range(OPTIONS))
        receipt = unique(files[f'receipts/{i:03d}_receipt.json'])
        assert sha(files[f'receipts/{i:03d}_receipt.json']) == row['receipt_sha256']
        assert receipt['row_id'] == row['row_id'] and receipt['input_id'] == row['input_id']
        assert receipt['target_class'] == row['target_class']
        y = row['target_class']
        assert type(y) is int and 0 <= y < OPTIONS
        words = {}
        for key in ('X', 'H', 'PRICE_logits'):
            record = row[key]
            raw = files['train32_' + key + '.f32le'][record['offset']:record['offset'] + record['bytes']]
            assert sha(raw) == record['sha256']
            words[key] = scaled_f32(raw)
        X = [words['X'][k * HIDDEN:(k + 1) * HIDDEN] for k in range(OPTIONS)]
        H = [words['H'][k * HIDDEN:(k + 1) * HIDDEN] for k in range(OPTIONS)]
        logits = words['PRICE_logits']
        assert len(words['X']) == len(words['H']) == OPTIONS * HIDDEN and len(logits) == OPTIONS
        anchor = {'parent': [], 'latest': []}
        anchor_records = []
        point_errors = []
        for option in range(OPTIONS):
            item = {'option': option, 'parent': [], 'latest': []}
            for version in ('parent', 'latest'):
                intervals = []
                for k in MASK:
                    z = Fraction(sum(a * b for a, b in zip(W1[version][k], X[option]))
                                 + bias[k] * F32_UNIT, PRODUCT_UNIT)
                    interval = gelu.enclose(z)
                    intervals.append(interval)
                    item[version].append({'coordinate': k, 'preactivation': fj(z), 'GELU': ij(interval)})
                    counts['analytic_preactivation_dots'] += 1
                    counts['analytic_preactivation_scalar_products'] += HIDDEN
                anchor[version].append(intervals)
            error_intervals = [(Fraction(H[option][k], F32_UNIT) - anchor['latest'][option][k][1],
                                Fraction(H[option][k], F32_UNIT) - anchor['latest'][option][k][0]) for k in MASK]
            error_lo = sqrt_interval(sum(abs_lower(value) ** 2 for value in error_intervals))[0]
            error_hi = sqrt_interval(sum(abs_upper(value) ** 2 for value in error_intervals))[1]
            max_current_anchor = max(max_current_anchor, error_hi)
            item['current_captured_minus_ideal_masked_hidden_error_norm'] = ij((error_lo, error_hi))
            point_errors.append(error_intervals)
            anchor_records.append(item)
        pairs = []
        for j in range(OPTIONS):
            if j == y:
                continue
            outside_d = [H[y][k] - H[j][k] for k in range(4, HIDDEN)]
            outside_margin = Fraction(sum(wp[k] * outside_d[k - 4] for k in range(4, HIDDEN)), PRODUCT_UNIT)
            outside_norm_squared = Fraction(sum(value * value for value in outside_d), PRODUCT_UNIT)
            margin_low = margin_high = outside_margin
            norm_squared_upper = outside_norm_squared
            current_error_pair_squared = Fraction(0)
            for k in MASK:
                interval = (anchor['parent'][y][k][0] - anchor['parent'][j][k][1],
                            anchor['parent'][y][k][1] - anchor['parent'][j][k][0])
                weighted = scaled_interval(Fraction(wp[k], F32_UNIT), interval)
                margin_low += weighted[0]
                margin_high += weighted[1]
                norm_squared_upper += abs_upper(interval) ** 2
                point_interval = (point_errors[y][k][0] - point_errors[j][k][1],
                                  point_errors[y][k][1] - point_errors[j][k][0])
                current_error_pair_squared += abs_upper(point_interval) ** 2
            d_upper = sqrt_interval(norm_squared_upper)[1]
            c_squared = Fraction(max(sum((a + b) ** 2 for a, b in zip(X[y], X[j])),
                                    sum((a - b) ** 2 for a, b in zip(X[y], X[j]))), PRODUCT_UNIT)
            c_upper = sqrt_interval(c_squared)[1]
            per_bin = []
            for k, low, high, w1_upper in bins:
                value = margin_high + high * d_upper + GELU_L * c_upper * (masked_wp_norm + high) * w1_upper
                per_bin.append((k, value))
                counts['fixed_bin_upper_bound_evaluations'] += 1
            maximizing_bin, upper = max(per_bin, key=lambda item: item[1])
            merged_current_margin = Fraction(sum(w * (a - b) for w, a, b in zip(wc, H[y], H[j])), PRODUCT_UNIT)
            original_margin = Fraction(logits[y] - logits[j], F32_UNIT)
            observed_residual = abs(original_margin - merged_current_margin)
            max_current_margin_residual = max(max_current_margin_residual, observed_residual)
            eta_current = sqrt_interval(current_error_pair_squared)[1]
            strict = upper < 0
            tie_loss = upper == 0 and j < y
            pairs.append({'competitor': j, 'parent_partial_margin': ij((margin_low, margin_high)),
                          'parent_partial_hidden_difference_norm_upper': fj(d_upper),
                          'X_pair_C_squared': fj(c_squared), 'X_pair_C_upper': fj(c_upper),
                          'joint_margin_upper': fj(upper), 'maximizing_fixed_bin': maximizing_bin,
                          'strictly_excluded': strict, 'tie_only_excluded': tie_loss,
                          'eta_allowance_if_sigma_zero': fj((-upper) / runtime_eta_coefficient) if strict else None,
                          'sigma_allowance_if_eta_zero': fj(-upper) if strict else None,
                          'current_point_only': {
                              'captured_logits_margin': fj(original_margin),
                              'merged_current_on_captured_H_margin': fj(merged_current_margin),
                              'unmerged_margin_residual_absolute': fj(observed_residual),
                              'masked_hidden_pair_error_norm_upper': fj(eta_current),
                              'total_current_margin_error_upper': fj(observed_residual + masked_wc_norm * eta_current)}})
            counts['pair_upper_bounds'] += 1
            counts['current_point_merged_margin_checks'] += 1
        witnesses = [value for value in pairs if value['strictly_excluded'] or value['tie_only_excluded']]
        witness = min(witnesses, key=lambda value: fparse(value['joint_margin_upper'])) if witnesses else None
        (excluded if witness else unresolved).append(i)
        evidence['rows'].append({'row': i, 'row_id': row['row_id'], 'input_id': row['input_id'],
                                  'target': y, 'original_unmerged_baseline_correct': old_correct[i],
                                  'ideal_partial_family_top1_excluded': bool(witness),
                                  'witness_competitor': witness['competitor'] if witness else None,
                                  'anchors': anchor_records, 'pairs': pairs})
        counts['completed_rows'] += 1
    assert counts['analytic_preactivation_dots'] == counts['analytic_scalar_GELU_enclosures'] == 1792
    assert counts['analytic_preactivation_scalar_products'] == 1376256
    assert counts['pair_upper_bounds'] == counts['current_point_merged_margin_checks'] == 192
    assert counts['fixed_bin_upper_bound_evaluations'] == 192 * len(bins)
    assert 'numpy' not in sys.modules and 'torch' not in sys.modules
    return {'status': 'JOINT_IDEAL_UPPER_BOUNDS_COMPLETE',
            'excluded_rows': excluded, 'unresolved_rows': unresolved,
            'old_wrong_rows_still_not_excluded': [i for i in unresolved if not old_correct[i]],
            'ideal_partial_family_top1_count_upper': ROWS - len(excluded),
            'current_point_max_masked_hidden_anchor_error_upper': fj(max_current_anchor),
            'current_point_max_unmerged_margin_residual': fj(max_current_margin_residual),
            'actual_F32_uniform_error_bound_established': False,
            'floating_admission_outer_bound_established': False,
            'positive_upper_bound_implies_feasible_candidate': False,
            'candidate_created': False,
            'scope': p['claim_scope']}


def main():
    parser = argparse.ArgumentParser()
    for name in ('protocol', 'protocol-sha', 'source-sha', 'out'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    raw_protocol = read_pin(args.protocol, args.protocol_sha)
    p = unique(raw_protocol)
    assert p['status'] == 'FROZEN_APPROVED_ONCE'
    assert sha(Path(__file__).read_bytes()) == args.source_sha == p['source_sha256']
    assert p['fixed_algorithm'] == {'grid_bits': GRID_BITS, 'sqrt_fractional_bits': BITS,
                                    'GELU_L_numerator': 113, 'GELU_L_denominator': 100,
                                    'Taylor_even_degree': 32, 'Taylor_odd_degree': 33,
                                    'Machin_atan_terms': 32, 't_radius_bins': 64,
                                    'editable_W1_rows': list(MASK), 'rows': ROWS, 'options': OPTIONS}
    limits = p['budgets']
    assert limits['address_space_limit_bytes'] == limits['memory_max_bytes'] == 512 * 1024 ** 2
    assert limits['per_file_size_limit_bytes'] == limits['result_bytes'] == 8 * 1024 ** 2
    assert limits['open_file_limit'] == 64 and limits['cpu_seconds'] == 60 and limits['wall_seconds'] == 90
    resource.setrlimit(resource.RLIMIT_AS, (limits['address_space_limit_bytes'],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits['per_file_size_limit_bytes'],) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    assert len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15
    def alarm(signum, frame):
        raise TimeoutError('FROZEN_WALL_LIMIT')
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(90)
    out = Path(args.out)
    assert str(out) == p['output_directory']
    out.mkdir(mode=0o700, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    counts = dict.fromkeys(('verified_input_files', 'verified_input_bytes', 'full_layer_budget_checks',
                            'analytic_preactivation_dots', 'analytic_preactivation_scalar_products',
                            'analytic_scalar_GELU_enclosures', 'distinct_GELU_grid_knots',
                            'GELU_tail_enclosures', 'pair_upper_bounds', 'fixed_bin_upper_bound_evaluations',
                            'current_point_merged_margin_checks', 'completed_rows', 'new_candidate',
                            'new_fit', 'new_SVD', 'new_encoder', 'new_model_runtime_forward',
                            'historical480_tensor_reads', 'failed552_output_reads'), 0)
    evidence = {'rows': []}
    result = {'status': 'FAILED_BEFORE_COMPLETE'}
    try:
        result = analyze(p, counts, evidence)
    except Exception as error:
        result = {'status': 'FAILED_BOUND_EVENT', 'error_type': type(error).__name__, 'error': str(error)}
        traceback.print_exc()
    finally:
        signal.alarm(0)
        result.update(counts=counts, cpu_seconds=time.process_time() - cpu,
                      wall_seconds=time.monotonic() - started,
                      cost_scope='INPUT_VERIFICATION_AND_ANALYSIS_BEFORE_OUTPUT_SERIALIZATION; durable process metadata records the outer event separately',
                      maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      runtime={'python': sys.version, 'executable': sys.executable,
                               'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.nice(0),
                               'resource_limits': {'AS': resource.getrlimit(resource.RLIMIT_AS),
                                                   'FSIZE': resource.getrlimit(resource.RLIMIT_FSIZE),
                                                   'NOFILE': resource.getrlimit(resource.RLIMIT_NOFILE),
                                                   'CPU': resource.getrlimit(resource.RLIMIT_CPU)},
                               'numpy_imported': 'numpy' in sys.modules, 'torch_imported': 'torch' in sys.modules},
                      source_sha256=args.source_sha, protocol_sha256=args.protocol_sha,
                      input_manifest_sha256=p['input_manifest_sha256'])
        output_records = []
        for name, value in [('RESULT.json', result), ('DETAILED_BOUNDS.private.json', evidence)]:
            raw = jb(value)
            assert len(raw) <= limits['result_bytes']
            with (out / name).open('xb') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            output_records.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw)})
        raw = jb(output_records)
        with (out / 'OUTPUT_MANIFEST.json').open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] == 'JOINT_IDEAL_UPPER_BOUNDS_COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
