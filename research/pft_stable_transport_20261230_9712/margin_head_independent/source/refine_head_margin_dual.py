"""New exact dual witnesses only; original stored candidate remains unchanged."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time
import numpy as np
import audit_head_margin as audit_math

AUDIT_SHA = 'bdca032141daace367431f90d80f444ab104edf59e4a7f39cbd5d8c0f5310a08'
WITNESS_SHA = '0a56143d69a11833dd9abe5ef56990c459d7cdd84e4f06123b8084dd7de458c7'
MATH_SOURCE_SHA = '61a519f93b69006922326cb5b207a505da91503341b247414137238bf0a3743c'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fraction(value):
    return Fraction(int(value['numerator']), int(value['denominator']))


def ray(c, q):
    if q < 0:
        raise ValueError('negative Gram quadratic')
    if q == 0:
        if c > 0:
            return {'unbounded': True, 'scale': None, 'bound': None}
        return {'unbounded': False, 'scale': Fraction(0), 'bound': Fraction(0)}
    scale = max(c, Fraction(0))/q
    lower = max(c, Fraction(0))**2/(2*q)
    if scale < 0 or scale*c-scale*scale*q/2 != lower or lower < c-q/2:
        raise ArithmeticError('ray identity or raw-bound domination failed')
    return {'unbounded': False, 'scale': scale, 'bound': lower}


def bareiss_solve(matrix, rhs):
    n = len(rhs)
    if len(matrix) != n or any(len(row) != n for row in matrix):
        raise ValueError('linear solve shape mismatch')
    if n == 0:
        return []
    common = math.lcm(*(x.denominator for row in matrix for x in row), *(x.denominator for x in rhs))
    rows = [[int(x*common) for x in row]+[int(b*common)] for row, b in zip(matrix, rhs)]
    previous = 1
    for k in range(n-1):
        pivot = next((i for i in range(k, n) if rows[i][k] != 0), None)
        if pivot is None:
            raise ValueError('singular fixed-support Gram system')
        if pivot != k:
            rows[k], rows[pivot] = rows[pivot], rows[k]
        diagonal = rows[k][k]
        for i in range(k+1, n):
            for j in range(k+1, n+1):
                numerator = diagonal*rows[i][j]-rows[i][k]*rows[k][j]
                value, remainder = divmod(numerator, previous)
                if remainder:
                    raise ArithmeticError('Bareiss division was not exact')
                rows[i][j] = value
            rows[i][k] = 0
        previous = diagonal
    if rows[-1][-2] == 0:
        raise ValueError('singular fixed-support Gram system')
    solution = [Fraction(0)]*n
    for i in range(n-1, -1, -1):
        solution[i] = (Fraction(rows[i][-1])-sum((rows[i][j]*solution[j] for j in range(i+1, n)), Fraction(0)))/rows[i][i]
    if any(audit_math.dot(row, solution) != b for row, b in zip(matrix, rhs)):
        raise ArithmeticError('exact linear equation check failed')
    return solution


def kkt(gram, rhs, support):
    active = [[gram[i][j] for j in support] for i in support]
    solution = bareiss_solve(active, [rhs[i] for i in support])
    slacks = [sum((gram[i][j]*a for j, a in zip(support, solution)), Fraction(0))-rhs[i]
              for i in range(len(rhs))]
    q = sum((a*gram[i][j]*b for i, a in zip(support, solution)
             for j, b in zip(support, solution)), Fraction(0))
    primal = q/2
    dual = sum((a*rhs[i] for i, a in zip(support, solution)), Fraction(0))-q/2
    nonnegative, feasible = all(a >= 0 for a in solution), all(s >= 0 for s in slacks)
    complementary = all(a*slacks[i] == 0 for i, a in zip(support, solution))
    if q < 0 or not complementary or primal != dual:
        raise ArithmeticError('support equations did not imply exact stationarity/complementarity')
    return {'multipliers': solution, 'slacks': slacks, 'primal': primal, 'dual': dual,
            'multiplier_nonnegative': nonnegative, 'primal_feasible': feasible,
            'complementarity_exact': complementary, 'continuous_optimum_proved': nonnegative and feasible}


def controls():
    f = Fraction
    result = ray(f(2), f(4))
    assert result['scale'] == f(1, 2) and result['bound'] == f(1, 2)
    assert ray(f(-1), f(1))['bound'] == 0
    assert ray(f(0), f(0))['bound'] == 0 and ray(f(1), f(0))['unbounded']
    solution = bareiss_solve([[f(2), f(1)], [f(1), f(3)]], [f(1), f(2)])
    assert solution == [f(1, 5), f(3, 5)]
    assert bareiss_solve([[f(0), f(2)], [f(1), f(3)]], [f(4), f(7)]) == [f(1), f(2)]
    identity = [[f(1), f(0)], [f(0), f(1)]]
    assert kkt(identity, [f(1), f(1)], [0, 1])['continuous_optimum_proved']
    assert not kkt(identity, [f(1), f(1)], [0])['primal_feasible']
    negative = kkt([[f(1), f(1)], [f(1), f(2)]], [f(1), f(3)], [0, 1])
    assert not negative['multiplier_nonnegative'] and not negative['continuous_optimum_proved']
    try:
        kkt([[f(1), f(2)], [f(2), f(4)]], [f(1), f(1)], [0, 1])
    except ValueError as error:
        assert 'singular' in str(error)
    else:
        raise AssertionError('singular Gram control did not fail')
    return {'passed': True, 'known_ray_maximum': True, 'negative_c_zero_ray': True,
            'zero_q_and_unbounded_ray_controls': True, 'fractional_and_pivoted_linear_solve': True,
            'exact_identity_kkt_optimum': True, 'missing_constraint_negative_control': True,
            'negative_multiplier_kkt_control': True, 'singular_support_control': True}


def save(path, value, private=False):
    if path.exists():
        raise ValueError('preserve previous refinement output')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if private else 0o644)
    with os.fdopen(fd, 'w') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--controls-only', action='store_true')
    for name in ['inputs', 'candidate', 'audit', 'witness', 'protocol']:
        parser.add_argument('--'+name, type=Path)
    parser.add_argument('--protocol-sha256')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    code_hash = sha(Path(__file__))
    if sha(Path(audit_math.__file__)) != MATH_SOURCE_SHA:
        raise ValueError('reviewed exact arithmetic dependency changed')
    qualification = controls()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.controls_only:
        path = args.out/'HEAD_MARGIN_DUAL_REFINEMENT_CONTROLS.json'
        save(path, {'schema': 'hepta.margin.dual_refinement_controls.v1', 'source_sha256': code_hash,
                    'real_inputs_read': False, 'controls': qualification})
        print(json.dumps({'passed': True, 'sha256': sha(path)}))
        return
    if any(v is None for k, v in vars(args).items() if k != 'controls_only'):
        raise ValueError('all sealed inputs required')
    hashes = [(args.audit, AUDIT_SHA), (args.witness, WITNESS_SHA),
              (args.inputs, audit_math.INPUT_SHA), (args.protocol, args.protocol_sha256)]
    for path, expected in hashes:
        if sha(path) != expected:
            raise ValueError('refinement input identity mismatch: '+path.name)
    previous = json.loads(args.audit.read_text())
    old_witness = json.loads(args.witness.read_text())['record']
    hashes.append((args.candidate, previous['candidate_archive_sha256']))
    if sha(args.candidate) != hashes[-1][1]:
        raise ValueError('candidate archive changed')
    protocol = json.loads(args.protocol.read_text())
    if protocol['original_audit_sha256'] != AUDIT_SHA or protocol['original_private_witness_sha256'] != WITNESS_SHA:
        raise ValueError('refinement protocol binding mismatch')
    data = audit_math.read_npz(args.inputs)
    candidate = audit_math.read_npz(args.candidate)
    h, slots = data['captured_h3'], data['target_slots']
    order = [(g, int(t), k) for g, t in enumerate(slots) for k in range(7) if k != t]
    if len(order) != 36 or candidate['constraint_order'].tolist() != [list(x) for x in order]:
        raise ValueError('original constraint order changed')
    matrix = [[audit_math.exact(h[g, t, j])-audit_math.exact(h[g, k, j]) for j in range(768)] for g, t, k in order]
    denominator = max(x.denominator for row in matrix for x in row)
    if any(denominator % x.denominator for row in matrix for x in row):
        raise ArithmeticError('feature differences are not common dyadics')
    integer_rows = [[x.numerator*(denominator//x.denominator) for x in row] for row in matrix]
    gram = [[Fraction(sum(x*y for x, y in zip(a, b)), denominator**2) for b in integer_rows] for a in integer_rows]
    coefficient = audit_math.exact(data['b3'][0, 0])
    prior = [audit_math.exact(data['base_w3'][j])+coefficient*audit_math.exact(data['a3'][0, j]) for j in range(768)]
    prior_margins = [audit_math.dot(row, prior) for row in matrix]
    alpha = [audit_math.exact(x) for x in candidate['alpha']]
    if alpha != [fraction(x) for x in old_witness['raw_alpha_dyadics']] or any(x < 0 for x in alpha):
        raise ValueError('original raw nonnegative dual witness changed')
    support = [i for i, x in enumerate(alpha) if x > 0]
    q = sum((alpha[i]*gram[i][j]*alpha[j] for i in range(36) for j in range(36)), Fraction(0))
    prior_squared = fraction(old_witness['original_exact_physical_head_squared_norm'])
    stored_p = fraction(old_witness['actual_stored_update_squared_norm'])/2
    results, witnesses = [], []
    for index, (name, threshold) in enumerate(audit_math.THRESHOLDS):
        rhs = [threshold-x for x in prior_margins]
        c = audit_math.dot(alpha, rhs)
        old = old_witness['primal_dual_problems'][index]
        if old['problem'] != name or fraction(old['dual']) != c-q/2:
            raise ArithmeticError('original raw dual value was not reproduced exactly')
        refined = ray(c, q)
        primal_feasible = old['stored_primal_feasible']
        if refined['unbounded']:
            if primal_feasible:
                raise ArithmeticError('unbounded dual conflicts with existing exact feasible candidate')
            ray_record = {'unbounded': True, 'finite_lower_bound': None}
            private_ray = {'q': audit_math.fraction_record(q), 'c': audit_math.fraction_record(c)}
        else:
            lower, scale = refined['bound'], refined['scale']
            if primal_feasible and lower > stored_p:
                raise ArithmeticError('refined weak duality failed')
            ray_record = {
                'unbounded': False, 'scale': audit_math.display(scale),
                'valid_dual_lower_bound': audit_math.display(lower),
                'improvement_over_original_raw_bound': audit_math.display(lower-(c-q/2)),
                'original_raw_witness_unchanged': True,
                'new_witness_is_nonnegative': all(scale*a >= 0 for a in alpha),
                'stored_primal_upper_bound': audit_math.display(stored_p) if primal_feasible else None,
                'valid_primal_dual_gap': audit_math.display(stored_p-lower) if primal_feasible else None,
                'gap_divided_by_stored_primal': audit_math.display((stored_p-lower)/stored_p)
                    if primal_feasible and stored_p > 0 else None,
                'stored_norm_over_optimum_norm_upper': audit_math.outward(audit_math.sqrt_bounds(stored_p/lower))
                    if primal_feasible and lower > 0 else None,
                'enclosure_of_minimum_required_normalized_norm_lower_bound': audit_math.outward(audit_math.sqrt_bounds(2*lower/prior_squared))
                    if lower > 0 and prior_squared > 0 else None,
            }
            private_ray = {'q': audit_math.fraction_record(q), 'c': audit_math.fraction_record(c),
                           'scale': audit_math.fraction_record(scale), 'lower_bound': audit_math.fraction_record(lower)}
        try:
            checked_kkt = kkt(gram, rhs, support)
            optimal = checked_kkt['continuous_optimum_proved']
            if optimal and primal_feasible and checked_kkt['primal'] > stored_p:
                raise ArithmeticError('exact optimum exceeds existing feasible candidate')
            kkt_record = {
                'status': 'solved_exactly', 'support_size': len(support), 'support_changed': False,
                'linear_equations_verified_exactly': True,
                'all_multipliers_nonnegative': checked_kkt['multiplier_nonnegative'],
                'negative_multiplier_count': sum(x < 0 for x in checked_kkt['multipliers']),
                'all_36_primal_slacks_nonnegative': checked_kkt['primal_feasible'],
                'negative_primal_slack_count': sum(x < 0 for x in checked_kkt['slacks']),
                'minimum_primal_slack': audit_math.display(min(checked_kkt['slacks'])),
                'complementarity_exact': checked_kkt['complementarity_exact'],
                'continuous_minimum_norm_optimum_proved': optimal,
                'continuous_optimum_objective': audit_math.display(checked_kkt['primal']) if optimal else None,
                'valid_dual_lower_bound': audit_math.display(checked_kkt['dual']) if checked_kkt['multiplier_nonnegative'] else None,
                'stored_candidate_feasible_for_this_threshold': primal_feasible,
                'stored_primal_minus_proved_optimum': audit_math.display(stored_p-checked_kkt['primal'])
                    if optimal and primal_feasible else None,
                'stored_norm_over_proved_optimum_norm': audit_math.outward(audit_math.sqrt_bounds(stored_p/checked_kkt['primal']))
                    if optimal and primal_feasible and checked_kkt['primal'] > 0 else None,
                'model_weights_constructed_or_stored': False,
            }
            private_kkt = {key: checked_kkt[key] for key in ['multiplier_nonnegative', 'primal_feasible', 'complementarity_exact', 'continuous_optimum_proved']}
            private_kkt.update(multipliers=[audit_math.fraction_record(x) for x in checked_kkt['multipliers']],
                               all_constraint_slacks=[audit_math.fraction_record(x) for x in checked_kkt['slacks']],
                               primal=audit_math.fraction_record(checked_kkt['primal']),
                               dual=audit_math.fraction_record(checked_kkt['dual']))
        except Exception as error:
            kkt_record = {'status': 'not_established', 'support_size': len(support), 'support_changed': False,
                          'continuous_minimum_norm_optimum_proved': False,
                          'error': {'type': type(error).__name__, 'message': str(error)},
                          'model_weights_constructed_or_stored': False}
            private_kkt = kkt_record.copy()
        results.append({'problem': name, 'threshold': str(threshold),
                        'original_stored_primal_feasible': primal_feasible,
                        'analytic_ray': ray_record, 'original_support_kkt': kkt_record})
        witnesses.append({'problem': name, 'threshold': audit_math.fraction_record(threshold),
                          'analytic_ray': private_ray, 'original_support_kkt': private_kkt})
    immutable = all(sha(path) == expected for path, expected in hashes)
    immutable = immutable and sha(Path(__file__)) == code_hash and sha(Path(audit_math.__file__)) == MATH_SOURCE_SHA
    common = {'original_audit_sha256': AUDIT_SHA, 'original_private_witness_sha256': WITNESS_SHA,
              'input_sha256': audit_math.INPUT_SHA, 'candidate_archive_sha256': previous['candidate_archive_sha256'],
              'refinement_protocol_sha256': args.protocol_sha256, 'refinement_source_sha256': code_hash,
              'exact_arithmetic_source_sha256': MATH_SOURCE_SHA}
    private_path = args.out/'HEAD_MARGIN_DUAL_REFINEMENT.private.json'
    save(private_path, {'schema': 'hepta.head_margin.dual_refinement.private.v1', **common,
                        'original_raw_positive_support_indices': support, 'records': witnesses}, private=True)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    public = {'schema': 'hepta.head_margin.dual_refinement.v1', **common, 'complete': True,
              'created_after_original_results': True, 'controls': qualification,
              'original_raw_positive_support_size': len(support),
              'support_rule': 'Exact original alpha_i > 0; no tolerance, search, or support changes.',
              'records': results, 'original_raw_audit_retained_unchanged': immutable,
              'new_analytical_dual_witnesses': 2, 'fixed_support_exact_linear_solve_attempts': 2,
              'new_numerical_optimizer_calls': 0, 'new_model_forwards': 0, 'candidate_changes': 0,
              'new_model_weight_arrays_stored': 0,
              'private_witness_file': private_path.name, 'private_witness_sha256': sha(private_path),
              'scope': 'Continuous shared-head minimum-norm problem on the original captured-H3 dyadics. No new stored model candidate, native replay, changed body, or held-out inference.',
              'cost': {'wall_seconds_after_import': time.perf_counter()-started,
                       'process_cpu_seconds': usage.ru_utime+usage.ru_stime, 'peak_rss_kib': usage.ru_maxrss}}
    public_path = args.out/'HEAD_MARGIN_DUAL_REFINEMENT.json'
    save(public_path, public)
    print(json.dumps({'complete': True, 'original_evidence_unchanged': immutable,
                      'kkt_optimum_proved': [r['original_support_kkt']['continuous_minimum_norm_optimum_proved'] for r in results],
                      'public_sha256': sha(public_path), 'private_sha256': sha(private_path), 'cost': public['cost']}))


if __name__ == '__main__':
    main()
