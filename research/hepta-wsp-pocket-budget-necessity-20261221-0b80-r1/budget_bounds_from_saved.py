"""DRAFT: necessary budget bounds from saved any-four coefficients only.

No X/W/anchor decode, preactivation, GELU, model, fit or original-event replay.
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
import sys
import time
import traceback

BITS = 128
PROFILES = ('fixed_rows_0_3', 'any_at_most_four_rows', 'all_768_rows_relaxation')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

def f(value):
    return Fraction(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))

def fj(value):
    return {'numerator_hex': hex(value.numerator), 'denominator_hex': hex(value.denominator),
            'display_float': float(value)}

def sqrt_bounds(value, counts):
    assert value >= 0
    numerator, denominator = value.numerator << (2 * BITS), value.denominator
    q = isqrt(numerator // denominator)
    assert q * q * denominator <= numerator < (q + 1) ** 2 * denominator
    counts['directed_sqrt_enclosures'] += 1
    return (Fraction(q, 1 << BITS),
            Fraction(q if q * q * denominator == numerator else q + 1, 1 << BITS))

def excluded(upper, competitor, target):
    return upper < 0 or (upper == 0 and competitor < target)

def read_pin(path, expected, size):
    assert path.is_file() and not path.is_symlink()
    before = path.stat()
    assert before.st_size == size and size <= 4 * 1024 ** 2
    raw = path.read_bytes()
    after = path.stat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
    assert len(raw) == size and sha(raw) == expected
    return raw

def analyze(protocol, counts, detail):
    root = Path(protocol['input_root'])
    data = {}
    for record in protocol['input_files']:
        name = record['path']
        assert Path(name).name == name and name not in data
        raw = read_pin(root / name, record['sha256'], record['bytes'])
        data[name] = json.loads(raw)
        counts['verified_input_files'] += 1
        counts['verified_input_bytes'] += len(raw)
    assert counts['verified_input_files'] == 3 and counts['verified_input_bytes'] == 1903896
    result, saved = data['RESULT.json'], data['DETAILED_BOUNDS.private.json']
    assert result['status'] == 'ANY_FOUR_FULL_IDEAL_UPPER_BOUNDS_COMPLETE'
    assert result['source_sha256'] == protocol['original_source_sha256']
    assert result['protocol_sha256'] == protocol['original_protocol_sha256']
    for record in data['OUTPUT_MANIFEST.json']:
        if record['path'] in ('RESULT.json', 'DETAILED_BOUNDS.private.json'):
            bound = next(v for v in protocol['input_files'] if v['path'] == record['path'])
            assert record['sha256'] == bound['sha256'] and record['bytes'] == bound['bytes']
    assert len(saved['rows']) == 31
    b = saved['budgets']
    parent = {key: f(value) for key, value in b['parent_squared'].items()}
    delta = {key: f(value) for key, value in b['current_delta_squared'].items()}
    N, c2 = sum(parent.values()), delta['act_head.2']
    r12, r32 = f(b['W1_radius_squared']), f(b['W3_radius_squared'])
    G = f(b['joint_remaining_squared_after_fixed_current_ACT'])
    assert r12 == parent['scorer.1'] / 40000 and r32 == parent['scorer.3'] / 40000
    assert G == N / 160000 - c2
    assert 0 < r32 < G < r12
    R1, R3, RG = [sqrt_bounds(value, counts)[1] for value in (r12, r32, G)]
    parent_A_norm = sqrt_bounds(parent['scorer.1'], counts)[1]
    remaining_at_R3 = sqrt_bounds(G - r32, counts)[1]
    a = {name: f(b['support_W3_norm_upper'][name]) for name in PROFILES}
    assert 0 <= a[PROFILES[0]] <= a[PROFILES[1]] <= a[PROFILES[2]]
    all_a = a['all_768_rows_relaxation']
    assert all_a > 0 and all_a ** 2 >= parent['scorer.3']
    monotonic_margin = G - 2 * R3 ** 2 - all_a * R3
    assert monotonic_margin > 0, 'MONOTONIC_PRECONDITION_NOT_ESTABLISHED_NO_ALTERNATIVE_SOLVER'
    L = f(saved['constants']['GELU_L'])
    assert L == Fraction(113, 100)
    detail['budget_identity'] = {'parent_total_norm_squared': fj(N), 'fixed_ACT_delta_squared': fj(c2),
                                  'W1_radius_squared': fj(r12), 'W3_radius_squared': fj(r32),
                                  'remaining_joint_squared': fj(G),
                                  'W1_layer_radius_is_redundant_under_current_global': True,
                                  'derivative_numerator_uniform_positive_lower': fj(monotonic_margin),
                                  'monotonicity_scope': 'Scalar upper expression only, not actual neural margin or optimizer trajectory.',
                                  'R1_upper': fj(R1), 'R3_upper': fj(R3), 'sqrt_G_upper': fj(RG)}
    outcomes = {name: {'same_caps_closed_form_excluded_rows': [],
                       'global_removed_fixed_layers_excluded_rows': [],
                       'layers_removed_fixed_global_Cauchy_excluded_rows': [],
                       'fixed_W3_requires_W1_layer_increase_rows': [],
                       'fixed_global_requires_W3_layer_increase_rows': []} for name in PROFILES}
    for row in saved['rows']:
        i, y, j = row['row'], row['target'], row['preselected_competitor']
        M = f(row['full_ideal_parent_margin']['upper'])
        D = f(row['full_ideal_parent_hidden_difference_norm_upper'])
        K = L * f(row['X_pair_C_upper_reused'])
        # This fixed-data audit requires positive C. A zero-C input would fail
        # explicitly; it is never silently divided by zero or substituted.
        assert D >= 0 and K > 0
        entries = {}
        for name in PROFILES:
            A = a[name]
            old_u = f(row['same_full_ideal_graph_profile_results'][name]['joint_margin_upper'])
            old_strictly_excluded = old_u < 0
            denominator1 = K * (A + R3)
            assert denominator1 > 0
            U = M + R3 * D + denominator1 * remaining_at_R3
            assert U <= old_u, 'CLOSED_FORM_MUST_NOT_LOOSEN_SAVED_BIN_UPPER'
            rectangle = M + R3 * D + denominator1 * R1
            B = sqrt_bounds(D ** 2 + (K * A) ** 2, counts)[1]
            cauchy_global = M + B * RG + K * G / 2
            q1 = max(Fraction(0), -M - R3 * D) / denominator1
            q1_exceeds_layer = q1 ** 2 > r12
            denominator3 = D + K * RG
            assert denominator3 > 0
            q3 = max(Fraction(0), -M - K * A * RG) / denominator3
            q3_exceeds_layer = q3 ** 2 > r32
            # Layer-cap-free global lower bound: use the UP square root in the
            # denominator, so the resulting positive root is a LOWER bound.
            m = max(Fraction(0), -M)
            root_upper = sqrt_bounds(B ** 2 + 2 * K * m, counts)[1]
            denominator_global = B + root_upper
            joint_lower = Fraction(0) if m == 0 else 2 * m / denominator_global
            global_relative_lower = sqrt_bounds((joint_lower ** 2 + c2) / N, counts)[0]
            only_global = {'applicable_to_already_strictly_excluded_row_profile': old_strictly_excluded}
            if old_strictly_excluded:
                assert q1 > 0
                if q1_exceeds_layer:
                    only_global.update(status='NO_GLOBAL_RADIUS_CAN_REMOVE_NECESSARY_EXCLUSION_WITH_BOTH_LAYER_RADII_FIXED',
                                       required_global_relative_lower=None)
                else:
                    # The r32 term MUST be the original exact squared budget,
                    # not the upward-rounded R3 squared.
                    needed_joint = r32 + q1 ** 2
                    assert needed_joint > G
                    required_relative = sqrt_bounds((needed_joint + c2) / N, counts)[0]
                    only_global.update(status='NECESSARY_GLOBAL_BUDGET_INCREASE_LOWER_BOUND_ONLY',
                                       required_remaining_joint_squared_lower=fj(needed_joint),
                                       required_global_relative_lower=fj(required_relative),
                                       relative_to_original_global_limit_lower=fj(400 * required_relative))
            else:
                only_global.update(status='NO_GLOBAL_INCREASE_NECESSITY_INFERRED_FROM_PRIOR_NONEXCLUSION',
                                   required_global_relative_lower=None)
            for key, value in [('same_caps_closed_form_excluded_rows', U),
                               ('global_removed_fixed_layers_excluded_rows', rectangle),
                               ('layers_removed_fixed_global_Cauchy_excluded_rows', cauchy_global)]:
                if excluded(value, j, y):
                    outcomes[name][key].append(i)
            if q1_exceeds_layer:
                outcomes[name]['fixed_W3_requires_W1_layer_increase_rows'].append(i)
            if q3_exceeds_layer:
                outcomes[name]['fixed_global_requires_W3_layer_increase_rows'].append(i)
            entries[name] = {'saved_same_caps_bin_upper': fj(old_u), 'same_caps_closed_form_upper': fj(U),
                             'global_removed_fixed_layer_caps_upper': fj(rectangle),
                             'layer_caps_removed_fixed_global_Cauchy_upper': fj(cauchy_global),
                             'necessary_W1_norm_given_fixed_W3_cap_lower': fj(q1),
                             'necessary_W1_relative_given_fixed_W3_cap_lower': fj(q1 / parent_A_norm),
                             'fixed_W3_necessary_W1_norm_exceeds_original_layer_cap': q1_exceeds_layer,
                             'necessary_W3_norm_given_fixed_global_lower': fj(q3),
                             'necessary_W3_relative_given_fixed_global_lower': fj(q3 / all_a),
                             'fixed_global_necessary_W3_norm_exceeds_original_layer_cap': q3_exceeds_layer,
                             'layer_caps_free_necessary_joint_norm_lower': fj(joint_lower),
                             'layer_caps_free_necessary_global_relative_lower': fj(global_relative_lower),
                             'only_global_relaxation_with_fixed_layer_caps': only_global,
                             'positive_upper_or_budget_lower_does_not_prove_feasibility': True}
            counts['profile_pair_analyses'] += 1
        detail['rows'].append({'row': i, 'target': y, 'competitor': j,
                                'M_upper': fj(M), 'D_upper': fj(D), 'K_upper': fj(K),
                                'saved_support_row_count_lower': row['minimum_row_count_not_excluded_by_support_mass'],
                                'profiles': entries})
        counts['completed_source_rows'] += 1
    assert counts['completed_source_rows'] == 31 and counts['profile_pair_analyses'] == 93
    assert counts['directed_sqrt_enclosures'] <= 377
    assert 'torch' not in sys.modules and 'numpy' not in sys.modules
    return {'status': 'SAVED_COEFFICIENT_BUDGET_NECESSITY_COMPLETE', 'outcomes': outcomes,
            'W1_single_layer_cap_redundant_at_original_global': True,
            'scalar_upper_monotone_through_original_W3_cap': True,
            'actual_model_budget_causality_or_feasibility_established': False,
            'actual_production_budget_changed': False, 'scope': protocol['claim_scope']}

def main():
    parser = argparse.ArgumentParser()
    for name in ('protocol', 'protocol-sha', 'source-sha', 'out'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes()
    assert sha(raw) == args.protocol_sha
    p = json.loads(raw)
    assert p['status'] == 'FROZEN_APPROVED_ONCE'
    assert sha(Path(__file__).read_bytes()) == args.source_sha == p['source_sha256']
    assert p['sqrt_fractional_bits'] == 128
    limits = p['budgets']
    assert limits['memory_max_bytes'] == limits['address_space_limit_bytes'] == 256 * 1024 ** 2
    assert limits['cpu_seconds'] == 10 and limits['python_wall_seconds'] == 20
    assert limits['per_file_size_limit_bytes'] == 2 * 1024 ** 2
    assert limits['aggregate_output_bytes'] == 5 * 1024 ** 2 and limits['open_file_limit'] == 64
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 ** 2,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 ** 2,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    assert len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15
    def timeout(signum, frame):
        raise TimeoutError('FIXED_20_SECOND_WALL_LIMIT')
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(20)
    started, cpu = time.monotonic(), time.process_time()
    out = Path(args.out)
    assert str(out) == p['output_directory']
    out.mkdir(mode=0o700, exist_ok=False)
    counts = dict.fromkeys(('verified_input_files', 'verified_input_bytes', 'directed_sqrt_enclosures',
                            'completed_source_rows', 'profile_pair_analyses', 'new_X_W_or_anchor_decodes',
                            'new_preactivation_or_GELU_evaluations', 'new_model_runtime_calls',
                            'new_optimizer_or_fit', 'original_any4_event_reruns', 'production_budget_changes'), 0)
    detail = {'rows': []}
    result = {'status': 'FAILED_BEFORE_COMPLETE'}
    try:
        result = analyze(p, counts, detail)
    except Exception as error:
        traceback.print_exc()
        result = {'status': 'FAILED_SAVED_COEFFICIENT_AUDIT', 'error_type': type(error).__name__, 'error': str(error)}
    result.update(counts=counts, source_sha256=args.source_sha, protocol_sha256=args.protocol_sha,
                  runtime={'python': sys.version, 'executable': sys.executable,
                           'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.nice(0),
                           'resource_limits': {'AS': resource.getrlimit(resource.RLIMIT_AS),
                                               'CPU': resource.getrlimit(resource.RLIMIT_CPU),
                                               'FSIZE': resource.getrlimit(resource.RLIMIT_FSIZE),
                                               'NOFILE': resource.getrlimit(resource.RLIMIT_NOFILE)},
                           'torch_imported': 'torch' in sys.modules, 'numpy_imported': 'numpy' in sys.modules})
    records = []
    for name, value in [('RESULT.json', result), ('DETAIL.json', detail)]:
        raw = jb(value)
        assert len(raw) <= 2 * 1024 ** 2
        with (out / name).open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        records.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw)})
    raw = jb(records)
    aggregate_bytes = sum(item['bytes'] for item in records) + len(raw)
    assert len(raw) <= 64 * 1024 and aggregate_bytes <= 5 * 1024 ** 2
    with (out / 'OUTPUT_MANIFEST.json').open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    terminal = {'cpu_seconds_after_artifact_fsync': time.process_time() - cpu,
                'wall_seconds_after_artifact_fsync': time.monotonic() - started,
                'maxrss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                'aggregate_artifact_bytes': aggregate_bytes,
                'output_manifest_sha256': sha(raw), 'durable_exit_zero_still_required': True,
                'scope': 'After all artifact fsync, before terminal stdout flush/interpreter teardown. Watchdog active through stdout flush.'}
    assert terminal['wall_seconds_after_artifact_fsync'] <= 20
    print(json.dumps({'result': result, 'terminal': terminal}, sort_keys=True), flush=True)
    signal.alarm(0)
    return 0 if result['status'] == 'SAVED_COEFFICIENT_BUDGET_NECESSITY_COMPLETE' else 1

if __name__ == '__main__':
    raise SystemExit(main())
