"""Exactly ten preregistered cases, new V3 execution rather than old recovery."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os
import sys
import time
import traceback

import exact_control as ec
import reference_enumeration as ref

INPUT_SHA = '100f0648d77ce641e1720472f6ae33f9b887d1138777d59b5441a2b228e64500'
INPUT_BYTES = 25481
EXPECTED_CASES = ('S01', 'E01', 'E02', 'E03', 'E04', 'C01', 'C02', 'R01', 'R02', 'R03')
EXPECTED_ENUMERATIONS = (20, 404, 404, 404)


def project(v):
    if type(v) is F:
        return {'numerator': str(v.numerator), 'denominator': str(v.denominator)}
    if type(v) is tuple:
        return {'tuple': [project(x) for x in v]}
    if type(v) is list:
        return [project(x) for x in v]
    if type(v) is dict:
        if any(type(k) is not str for k in v):
            raise TypeError('Only explicit string dictionary keys')
        return {k: project(x) for k, x in v.items()}
    if v is None or type(v) in (str, int, bool, float):
        return v
    raise TypeError('Undeclared qualification value: ' + type(v).__name__)


def raw(v):
    return (json.dumps(project(v), ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode()


def write_new(path, value):
    data = raw(value)
    with open(path, 'xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return {'name': path.name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def append(f, value):
    f.write(raw(value))
    f.flush()


def ce_rows(values):
    values = tuple(values)
    if len(values) != 2:
        raise ValueError('The saved comparison has exactly two fixed contexts')
    a = [ec.exp_interval(-ec.ETA * x) for x in values]
    lo, hi = sum(x[0] for x in a) / 2, sum(x[1] for x in a) / 2
    result = (-ec.log_interval(hi)[1] / ec.ETA, -ec.log_interval(lo)[0] / ec.ETA)
    if result[1] - result[0] > ec.WIDTH:
        raise ValueError('Unchanged saved-row CE interval width')
    return result


def best_rows(rows):
    """Equal context weights: identical sorted payoffs are exact CE ties."""
    winner = 0
    intervals = tuple(ce_rows(row) for row in rows)
    for i in range(1, len(rows)):
        if tuple(sorted(rows[i])) == tuple(sorted(rows[winner])):
            continue
        if ec.greater_interval(intervals[i], intervals[winner]):
            winner = i
    return winner, intervals


def saved_optional_oracle(input_path):
    data = input_path.read_bytes()
    if len(data) != INPUT_BYTES or hashlib.sha256(data).hexdigest() != INPUT_SHA:
        raise ValueError('Published compact bytes must match before parsing')
    values = json.loads(data)
    tables = []
    for owner in ('baseline', 'shared'):
        for semantic, fee_key in (('net_exact_quality', 'critic_exact'),
                                  ('net_saved_binary64_words', 'critic_word')):
            q = tuple(tuple(F(x) for x in row) for row in values[owner][semantic])
            fee = tuple(F(x) for x in values[owner][fee_key])
            if len(q) != 2 or any(len(row) != 16 for row in q) or min(fee) <= 0:
                raise ValueError('Fixed sixteen-mask, two-context table')
            static_rows = tuple(tuple(row[b] for row in q) for b in range(16))
            static_best, static_ce = best_rows(static_rows)
            row_max = tuple(max(row) for row in q)
            option_rows = tuple(tuple(max(row[b], top - k) for row, top, k in zip(q, row_max, fee))
                                for b in range(16))
            option_best, option_ce = best_rows(option_rows)
            base, option = static_ce[static_best], option_ce[option_best]
            exact_tie = tuple(sorted(static_rows[static_best])) == tuple(sorted(option_rows[option_best]))
            free_gain = (F(), F()) if exact_tie else (option[0] - base[1], option[1] - base[0])
            paid_gain = tuple(x - ec.P for x in free_gain)
            if paid_gain[1] >= 0:
                raise AssertionError('A critic paid on every row removes this saved-table oracle gain')
            if owner == 'baseline' and not exact_tie:
                raise AssertionError('Fixed baseline free-gate result')
            if owner == 'shared' and free_gain[0] <= 0:
                raise AssertionError('Fixed shared free-gate result')
            tables.append({
                'owner': owner, 'semantics': semantic,
                'context_identities': values[owner]['row_identities'],
                'query_critic_costs': fee, 'additional_common_gate_cost': ec.P,
                'all_static_rows': static_rows, 'all_static_CE': static_ce,
                'best_static_mask': static_best, 'all_fixed_bypass_option_rows': option_rows,
                'all_option_CE': option_ce, 'best_fixed_bypass_mask': option_best,
                'free_gate_gain_interval': free_gain,
                'common_paid_gate_gain_interval': paid_gain,
                'exact_tie_by_same_equal_weight_multiset': exact_tie,
                'target_side_upper_bound_not_a_deployable_visible_gate': True,
            })
    return {'tables': tuple(tables), 'table_count': 4,
            'fixed_bypass_menu_evaluations': 64, 'new_target_reads': 0,
            'input': {'bytes': len(data), 'sha256': INPUT_SHA}}


def entropic_case(accuracy, depth, budget, expected_count, output, case_id):
    result = ec.solve_entropic(F(1, 2), accuracy, depth, budget)
    enumerated = ref.trees(depth)
    if len(enumerated) != expected_count:
        raise AssertionError('Fixed independent tree count')
    best = None
    feasible = 0
    independent_file = output / (case_id + '.REFERENCE_RETURNS.jsonl')
    with open(independent_file, 'xb') as log:
        try:
            for index, tree in enumerate(enumerated):
                record = ref.score_tree(tree, F(1, 2), accuracy, budget)
                # Retain the complete independent return before any comparison.
                append(log, {'index': index, 'return': record})
                if record['admissible']:
                    feasible += 1
                    if best is None or ec.better_loss(record['moment_polynomial'], best['moment_polynomial']):
                        best = record
        finally:
            log.flush()
            os.fsync(log.fileno())
    if best is None or best['moment_polynomial'] != result['moment']:
        raise AssertionError('Bellman optimum must equal independent physical-path enumeration')
    if result['max_path_work'] > budget or best['max_path_resource'] > budget:
        raise AssertionError('Every chosen complete path must fit the resource budget')
    stop = ((ec.EMIT + 4 * ec.P, F(3, 8)),)
    stop_value = ec.ce_moment(stop)
    if accuracy == F(4, 5) and depth == 2 and budget == 42:
        if result['policy'][0] != 'query' or result['value_interval'][0] <= stop_value[1]:
            raise AssertionError('The fixed two-query informative case must improve strictly')
    elif result['policy'] != ('emit', 9) or result['moment'] != stop:
        raise AssertionError('The other fixed cases retain immediate balanced output')
    content = independent_file.read_bytes()
    return {
        'input': (F(1, 2), accuracy, depth, budget), 'bellman': result,
        'enumerated': len(enumerated), 'feasible': feasible,
        'independent_best': best, 'reference_returns': {
            'name': independent_file.name, 'bytes': len(content),
            'sha256': hashlib.sha256(content).hexdigest()},
        'immediate_balanced_value_interval': stop_value,
        'improvement_interval': tuple(x - y for x, y in zip(result['value_interval'], reversed(stop_value))),
        'whole_path_budget_checked': True,
    }


def all_policy_box():
    """A common domain for ALL feasible policies, not only Bellman winners."""
    intervals = ((F(-1, 100), F(3, 8)), (F(-3, 100), F(3, 8)), (F(-5, 100), F(3, 8)))
    if ec.EMIT + 5 * ec.P >= F(1, 100):
        raise AssertionError('All sixteen terminal masks fit the fixed lower terminal bound')
    # exp(3/2) exceeds four already at the nonnegative cubic Taylor partial sum.
    taylor_partial = sum((F(1), F(3, 2), F(9, 8), F(27, 48)))
    if taylor_partial <= 4:
        raise AssertionError('Terminal gross less than3/8')
    rows = []
    for k in (1, 2):
        old_lo, old_hi = intervals[k - 1]
        new_lo, new_hi = intervals[k]
        lower_rhs = old_lo - ec.AMPLITUDE * ((old_hi - old_lo) / 2) ** 2
        proposed_root = new_lo + ec.QUERY + ec.P
        residual = ec.polynomial(proposed_root) - lower_rhs
        if residual > 0 or new_hi != old_hi or ec.AMPLITUDE < 0:
            raise AssertionError('Uniform all-policy recursive value-domain induction')
        rows.append({'depth': k, 'children': intervals[k - 1], 'node': intervals[k],
                     'RHS_lower': lower_rhs, 'root_lower_witness': proposed_root,
                     'exact_lower_residual': residual})
    return {'intervals': intervals, 'terminal_exp_partial_sum': taylor_partial,
            'terminal_cash_upper': ec.EMIT + 5 * ec.P, 'induction': tuple(rows),
            'all_contained_in_comparison_BOX': all(ec.BOX[0] <= a <= b <= ec.BOX[1] for a, b in intervals),
            'entry_fee_outside_the_comparison_nodes': ec.P}


def c0_case(accuracy):
    domain = all_policy_box()
    before = len(ec.ROOT_CERTIFICATES)
    value = ec.solve_c0(F(1, 2), accuracy, 2, 42)
    if value['policy'] != ('emit', 9) or value['max_path_work'] != 4:
        raise AssertionError('Fixed C0 cases choose immediate balanced terminal')
    certs = tuple(ec.ROOT_CERTIFICATES[before:])
    if not certs or not domain['all_contained_in_comparison_BOX']:
        raise AssertionError('C0 certificates and the common full-policy domain')
    for c in certs:
        if c['whole_box']['strict_margin'] <= 0 or c['width'] > ec.WIDTH:
            raise AssertionError('Whole-box and exact outward root gate')
    return {'input': (F(1, 2), accuracy, 2, 42), 'coefficients': (ec.RHO, ec.KAPPA, ec.AMPLITUDE),
            'increments': (F(-1), F(1)), 'result': value,
            'all_policy_domain': domain, 'complete_C0_certificates': certs}


def expected_reject(name):
    calls = {
        'R01': lambda: ec.branches(F(3, 2), F(4, 5)),
        'R02': lambda: ec.solve_entropic(F(1, 2), F(4, 5), 3, 42),
        'R03': lambda: ec.c0_interval(((F(), F()), (F(1), F(1))), (F(1, 10000), F(9999, 10000))),
    }
    try:
        calls[name]()
    except ValueError as exc:
        return {'expected_type': 'ValueError', 'actual_type': type(exc).__name__,
                'message': str(exc), 'rejected': True}
    raise AssertionError('The fixed invalid input was not rejected')


def main():
    sys.set_int_max_str_digits(12000)
    if len(sys.argv) != 3:
        raise ValueError('Explicit output directory and published compact input')
    output, input_path = map(Path, sys.argv[1:])
    output.mkdir(exist_ok=False)
    started = time.monotonic()
    completed = []
    failure = None
    specs = [
        ('S01', {'saved_input_sha256': INPUT_SHA}, lambda: saved_optional_oracle(input_path)),
        ('E01', {'accuracy': F(4, 5), 'depth': 1, 'budget': 42},
         lambda: entropic_case(F(4, 5), 1, 42, 20, output, 'E01')),
        ('E02', {'accuracy': F(4, 5), 'depth': 2, 'budget': 42},
         lambda: entropic_case(F(4, 5), 2, 42, 404, output, 'E02')),
        ('E03', {'accuracy': F(4, 5), 'depth': 2, 'budget': 41},
         lambda: entropic_case(F(4, 5), 2, 41, 404, output, 'E03')),
        ('E04', {'accuracy': F(1, 2), 'depth': 2, 'budget': 42},
         lambda: entropic_case(F(1, 2), 2, 42, 404, output, 'E04')),
        ('C01', {'accuracy': F(4, 5), 'depth': 2, 'budget': 42}, lambda: c0_case(F(4, 5))),
        ('C02', {'accuracy': F(1, 2), 'depth': 2, 'budget': 42}, lambda: c0_case(F(1, 2))),
        ('R01', {'invalid_prior': F(3, 2)}, lambda: expected_reject('R01')),
        ('R02', {'invalid_depth': 3}, lambda: expected_reject('R02')),
        ('R03', {'insufficient_whole_box_weights': (F(1, 10000), F(9999, 10000))}, lambda: expected_reject('R03')),
    ]
    if tuple(x[0] for x in specs) != EXPECTED_CASES:
        raise AssertionError('Frozen case order')
    attempted = 0
    with open(output / 'JOURNAL.jsonl', 'xb') as journal:
        try:
            write_new(output / 'MASK_REDUCTION.json', ref.irrelevant_bits_dominance())
            for name, request, operation in specs:
                attempted += 1
                pin = write_new(output / (name + '.REQUEST.json'), request)
                append(journal, {'case': name, 'kind': 'REQUEST', 'artifact': pin})
                journal.flush(); os.fsync(journal.fileno())
                returned = operation()
                pin = write_new(output / (name + '.RETURN.json'), returned)
                completed.append({'case': name, 'return': pin, 'passed': True})
                append(journal, {'case': name, 'kind': 'RETURN', 'artifact': pin})
                journal.flush(); os.fsync(journal.fileno())
            if ec.COUNTS['root_certificates'] != 5 or ec.COUNTS['c0_calls'] != 6:
                raise AssertionError('Five successful C0 operators plus the one fixed rejection')
        except BaseException as exc:
            failure = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
            pin = write_new(output / 'FAILURE.original.json', failure)
            append(journal, {'kind': 'FAILURE', 'artifact': pin, 'completed_case_prefix': completed})
        finally:
            journal.flush(); os.fsync(journal.fileno())
    root_pin = write_new(output / 'COMPLETE_C0_CERTIFICATES.json', tuple(ec.ROOT_CERTIFICATES))
    result = {
        'schema': 'ndu.costly-information.requalification.v3',
        'passed': failure is None, 'actual_case_order': tuple(x['case'] for x in completed),
        'attempted_cases': attempted, 'completed_cases': completed,
        'previous_historical_top_level_attempts': 11,
        'historical_total_after_this_run': 11 + attempted,
        'old_originals_restored': False, 'new_author_source_identity': True,
        'old_statuses_retained': ('V1_FAILED', 'V2_PASSED_BEFORE_LOSS', 'LOST_AFTER_EXECUTOR_RESTART'),
        'fixed_cases': 10, 'independent_tree_count_if_complete': 1232,
        'counts': dict(ec.COUNTS), 'arithmetic_stats': dict(ec.pm.STATS),
        'original_vendor_exp_calls_limited_to': 600,
        'exponential_outer_cache': ec.exp_interval.cache_info()._asdict(),
        'all_C0_certificates': root_pin, 'failure': failure,
        'elapsed_seconds': time.monotonic() - started,
        'model_target_encoder_native_cloud_LP_calls': 0,
        'scope': 'Finite exact-input mathematics and previously published saved-row diagnostics only',
    }
    write_new(output / 'RESULT.json', result)
    print(json.dumps({'passed': result['passed'], 'cases': len(completed),
                      'historical_attempts': result['historical_total_after_this_run'],
                      'root_certificates': ec.COUNTS['root_certificates'],
                      'elapsed_seconds': result['elapsed_seconds']}, sort_keys=True), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
