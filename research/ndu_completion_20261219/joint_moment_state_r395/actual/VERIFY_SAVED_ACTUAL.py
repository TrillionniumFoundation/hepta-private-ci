"""Read-only independent arithmetic joins of saved results; no candidate imports."""
import hashlib
import json
import os
from fractions import Fraction as F
from pathlib import Path

ROOT = Path('/home/agent/ndu-r396-joint-moment-acceptance-v3')
RUN = Path('/home/agent/ndu-joint-moments-fixed8-282018-r395-v1')
SOURCE = Path('/home/agent/ndu-r395-joint-moment-state')
CHECKS = []


def check(label, value):
    CHECKS.append({'label': label, 'passed': bool(value)})
    if not value:
        raise ValueError(label)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def decode(value):
    if isinstance(value, dict):
        if set(value) == {'numerator_hex', 'denominator_hex'}:
            n, d = int(value['numerator_hex'], 16), int(value['denominator_hex'], 16)
            result = F(n, d)
            if d <= 0 or (result.numerator, result.denominator) != (n, d):
                raise ValueError('noncanonical rational')
            if hex(n) != value['numerator_hex'] or hex(d) != value['denominator_hex']:
                raise ValueError('noncanonical hex')
            return result
        return {k: decode(v) for k, v in value.items()}
    if isinstance(value, list):
        return [decode(v) for v in value]
    return value


def main():
    raw = (RUN / 'actual_v1/RESULT.json').read_bytes()
    check('actual pin', pin(raw) == {'bytes': 76812, 'sha256':
          'c0f99ef57fc4985aa060553c994f93c6066cda4c10b819bed588badef2552507'})
    actual, freeze = json.loads(raw), json.loads((RUN / 'RUN_FREEZE.json').read_bytes())
    q = decode(actual['qualification'])
    check('source before used after', actual['sources_before'] == actual['sources_used'] ==
          actual['sources_after'] == freeze['files'])
    for name, identity in freeze['files'].items():
        check('source ' + name, pin((RUN / name).read_bytes()) == identity)
    check('interpreter identity', actual['interpreter_before'] == actual['interpreter_after'] ==
          freeze['interpreter']['pin'] == pin(Path(freeze['interpreter']['path']).read_bytes()))
    outer = json.loads((RUN / 'transport_v1/RESULT.json').read_bytes())
    launch = json.loads((SOURCE / 'LAUNCH_RESULT.original.json').read_bytes())
    check('outer terminal', launch['chunk_id'] == '66f564' and launch['exit_code'] == 0
          and json.loads(launch['output']) == outer)
    check('child terminal', outer['exit_code'] == 0 and outer['terminal_known'] is True
          and outer['launch_attempted'] is True and outer['launch_returned'] is True
          and outer['first_error'] is None and outer['secondary_errors'] == []
          and outer['io_errors'] == [] and not outer['timed_out'])
    for stream in ('stdout', 'stderr'):
        check('complete ' + stream, outer[stream]['complete_after_terminal'] is True and
              pin((RUN / 'transport_v1' / (stream.upper() + '.original')).read_bytes()) ==
              {k: outer[stream][k] for k in ('bytes', 'sha256')})
    summary = json.loads((RUN / 'transport_v1/STDOUT.original').read_bytes())
    check('published child result', summary['status'] == summary['scientific_status'] == 'PASS'
          and summary['complete_result_retained'] is True and summary['result'] == pin(raw)
          and summary['first_error'] is None and summary['retention_error'] is None)
    check('actual success', actual['status'] == q['status'] == 'PASS' and
          actual['first_error'] is q['first_error'] is None and actual['secondary_errors'] == [])
    check('one entry', actual['module_imports_entered'] == actual['module_imports_returned'] == 2
          and actual['qualifier_entered'] == actual['qualifier_returned'] == 1)
    check('scope', all(actual[k] == 0 for k in ('h_service_calls', 'new_model_calls',
          'old_qualification_replays', 'provider_calls')) and all(actual[k] is False for k in
          ('HIA_execution', 'actual_generator_admitted', 'global_optimum_claimed',
           'physical_fee_calibration_established', 'standard_library_closure_pinned')))
    calls = {c['label']: c for c in q['candidate_calls']}
    complete = [c for c in calls.values() if c['journal']['status'] == 'COMPLETE']
    refused = [c for c in calls.values() if c['journal']['status'] == 'REFUSED']
    check('53=38+15', len(calls) == len(q['candidate_calls']) == q['calls_entered'] == 53
          and len(complete) == q['calls_returned'] == 38 and len(refused) == q['expected_refusals'] == 15
          and {c['label'] for c in refused} == {'R%02d' % i for i in range(1, 16)})
    for c in complete:
        check('return ' + c['label'], c['returned_value_recorded'] is True
              and isinstance(c['returned_value'], dict) and c['journal']['first_error'] is None)
    for c in refused:
        check('refusal ' + c['label'], c['returned_value_recorded'] is False
              and c['returned_value'] is None and c['journal']['first_error']['type'] == 'ValueError')
    for c in calls.values():
        j = c['journal']
        check('call scope ' + c['label'], all(j[k] == 0 for k in
              ('H_calls', 'budget_mutations', 'model_calls', 'provider_calls')) and
              j['physical_law_admitted'] is False and j['policy_activation'] is False)
    check('1084 operations', sum(c['journal']['checked_operations'] for c in complete)
          == q['accepted_arithmetic_operations'] == 1084)
    check('11 bits', max(c['journal']['maximum_fraction_bits'] for c in complete)
          == q['maximum_accepted_fraction_bits'] == 11)
    rows = {r['id']: r for r in q['rows']}
    check('eight laws', set(rows) == {'J%02d' % i for i in range(1, 9)})
    evaluations = {}
    for name, row in rows.items():
        atoms, saved = row['atoms'], row['moments']
        dimension, total = len(saved['m']), sum(a['count'] for a in atoms)
        probabilities = [F(a['count'], total) for a in atoms]
        computed = {}
        for field, fn in [('m', lambda a: a['discount']), ('a', lambda a: a['discount'] ** 2),
                          ('b', lambda a: a['discount'] * a['fee'])]:
            computed[field] = [sum((p * fn(a) for p, a in zip(probabilities, atoms)
                                   if a['next_state'] == j), F(0)) for j in range(dimension)]
        computed['c0'] = sum(p * a['fee'] for p, a in zip(probabilities, atoms))
        computed['d0'] = sum(p * a['fee'] ** 2 for p, a in zip(probabilities, atoms))
        check(name + ' joint moments', all(saved[k] == v for k, v in computed.items())
              and calls[name + ':reduce']['returned_value'] == saved)
        for item in row['evaluations']:
            values = tuple(item['values'])
            ys = [a['discount'] * values[a['next_state']] - a['fee'] for a in atoms]
            mean = sum(p * y for p, y in zip(probabilities, ys))
            second = sum(p * y * y for p, y in zip(probabilities, ys))
            result = {'mean': mean, 'second': second, 'variance': second - mean * mean}
            label = name + ':' + ','.join(map(str, values))
            check(label + ' direct measure', item['observed'] == result ==
                  calls[label]['returned_value'] and item['literal'] == [str(result[k]) for k in ('mean', 'second', 'variance')]
                  and item['direct'] == dict(result, payoffs=ys, probabilities=probabilities))
            evaluations[name, values] = (result, ys, probabilities)
    check('27 direct points', len(evaluations) == q['direct_references'] == 27)
    risk = {}
    for item in q['risk_rows']:
        key = item['id'], tuple(item['values'])
        v = evaluations[key][0]
        check('exact root ' + str(key), item['sqrt'] >= 0 and
              item['sqrt'] ** 2 == 1 + v['variance'] / item['delta'])
        computed = v['mean'] - item['beta'] * item['delta'] * (item['sqrt'] - 1)
        check('risk H ' + str(key), item['F'] == computed and item['H_2u_root'] == computed / 2)
        risk[key] = item
    check('seven risk points', len(risk) == q['exact_risk_references'] == 7)
    comparisons = 0
    for item in q['error_bounds']:
        left, right, bound = rows[item['left']]['moments'], rows[item['right']]['moments'], item['bound']
        lo = -max(left['gamma_max'], right['gamma_max']) - max(left['fee_max'], right['fee_max'])
        center, width = lo / 2, -lo
        dm = [a - b for a, b in zip(left['m'], right['m'])]
        da = [a - b for a, b in zip(left['a'], right['a'])]
        db = [a - b for a, b in zip(left['b'], right['b'])]
        dc, dd = left['c0'] - right['c0'], left['d0'] - right['d0']
        em = sum(map(abs, dm)) + abs(dc)
        e2 = sum(map(abs, da)) + 2 * sum(abs(b + center * m) for b, m in zip(db, dm)) + abs(dd + 2 * center * dc)
        expected = dict(payoff_lower=lo, payoff_upper=F(0), mean_error=em, centered_second_error=e2,
                        variance_error=e2 + width * em,
                        risk_function_error=(1 + F(1, 4) * width / 2) * em + F(1, 8) * e2)
        check(item['id'] + ' bound', bound == expected == calls[item['id']]['returned_value'])
        for row in item['comparisons']:
            values = tuple(row['values'])
            a, ay, ap = evaluations[item['left'], values]
            b, by, bp = evaluations[item['right'], values]
            gap = abs(sum(p * (y - center) ** 2 for p, y in zip(ap, ay)) -
                      sum(p * (y - center) ** 2 for p, y in zip(bp, by)))
            check(item['id'] + ' direct gap ' + str(values), row['mean_gap'] == abs(a['mean'] - b['mean']) <= em
                  and row['centered_second_gap'] == gap <= e2 and
                  row['variance_gap'] == abs(a['variance'] - b['variance']) <= bound['variance_error'])
            if 'risk_gap' in row:
                lr, rr = risk[item['left'], values], risk[item['right'], values]
                check(item['id'] + ' risk gap', lr['delta'] == rr['delta'] and
                      row['risk_gap'] == abs(lr['F'] - rr['F']) <= bound['risk_function_error'])
            comparisons += 1
    check('three bounds ten comparisons', len(q['error_bounds']) == 3 and comparisons == 10)
    for p in q['profiles']:
        slope = 1 + p['delta'] * (p['rho'] - p['lam'])
        payoff = p['gamma'] * p['value_bound'] + p['fee']
        check(p['id'] + ' sufficient conditions', 0 <= p['lam'] < p['rho'] and
              p['slope_lower'] == slope > p['gamma'] and p['payoff_bound'] == payoff and
              p['beta'] * payoff <= 1 and p['contraction'] == p['gamma'] / slope and
              (slope - p['gamma']) * p['value_bound'] >= p['fee'] + p['delta'] * p['reward_bound']
              and p['nonlinear_H_executed'] is False)
    check('three profiles', len(q['profiles']) == 3)
    return {'actual': pin(raw), 'outer_chunk_id': launch['chunk_id'], 'laws': 8,
            'candidate_entered': 53, 'candidate_returned': 38, 'expected_refusals': 15,
            'direct_points': 27, 'risk_points': 7, 'bound_comparisons': comparisons,
            'accepted_checked_operations': 1084, 'maximum_accepted_fraction_bits': 11,
            'source_before_used_after_equal': True, 'root_recomputed_from_saved_atoms': True,
            'new_candidate_or_qualifier_calls': 0, 'new_H_model_provider_solver_calls': 0,
            'physical_generator_or_fee_admitted': False, 'global_training_optimum_claimed': False}


report = {'schema': 'hepta.joint-moments.saved-actual-root-join.v1', 'status': 'STARTED'}
try:
    report.update(main())
    report['status'] = 'PASS_SAVED_ACTUAL_JOIN'
except BaseException as error:
    report.update(status='FAILED', first_error={'type': type(error).__name__, 'message': str(error)})
    raise
finally:
    report['checks'] = CHECKS
    report['check_count'] = len(CHECKS)
    report['passed_checks'] = sum(c['passed'] for c in CHECKS)
    raw = (json.dumps(report, indent=2, sort_keys=True) + '\n').encode()
    with (ROOT / 'ROOT_ACCEPTANCE.json').open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({k: report[k] for k in ('status', 'check_count', 'passed_checks')}))
