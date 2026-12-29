"""Independent exact enumeration and analytic identities, no scientific data."""
from fractions import Fraction as F
import itertools
import json
from pathlib import Path
import time
import hard_payoff_oracle as h

checks = []

def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise AssertionError(name)


def enumerated_value(moment, plus, actions):
    """Explicit terminal-path sum, separate from backward induction."""
    chosen = dict(zip(h.ACTIVE, actions))
    total = F(0)
    for path in h.PATHS:
        reach = F(1)
        prefix = ()
        for action, sign in path:
            pi = h.FLOOR + (1 - 3*h.FLOOR if chosen[prefix] == action else 0)
            p = plus[prefix, action]
            reach *= pi * (p if sign == 1 else 1-p)
            prefix += ((action, sign),)
        emit = F(1) if len(path) == 2 else h.FLOOR + (1 - 3*h.FLOOR if chosen[path] == 0 else 0)
        total += reach * emit * moment[path]
    return total


def run():
    started = time.monotonic()
    plus = {key: F(1, 3) if i % 2 else F(2, 5) for i, key in enumerate(h.INNOVATIONS)}
    fixtures = {
        'constant': {p: F(1) for p in h.PATHS},
        'costly_continuation': {p: F(1) + F(len(p), 10) for p in h.PATHS},
        'nonmyopic_continuation': {p: (F(2) if not p else F(3) if len(p) == 1 and p[0][0] == 1
                                      else F(4) if len(p) == 1 else F(1, 10) if p[0][0] == 1 else F(10))
                                   for p in h.PATHS},
    }
    summaries = []
    for name, moments in fixtures.items():
        outcome, detail = h.relaxed_row({p: h.Interval(m, m) for p, m in moments.items()}, plus)
        values = [(enumerated_value(moments, plus, choices), choices)
                  for choices in itertools.product(range(3), repeat=5)]
        best, choices = min(values)
        check(name + '/all243vertices', len(values) == 243)
        check(name + '/enumeration_in_interval', outcome.lo <= best <= outcome.hi)
        check(name + '/narrow', outcome.hi-outcome.lo < F(1, 1 << 80))
        greedy = tuple(detail[p]['upper_witness_action'] for p in h.ACTIVE)
        witness = enumerated_value(moments, plus, greedy)
        check(name + '/feasible_witness_upper', best <= witness <= outcome.hi)
        if name == 'constant':
            check(name + '/normalized_all_policies', all(v == 1 for v, _ in values))
        if name == 'costly_continuation':
            check(name + '/stop_at_all_nodes', choices == (0, 0, 0, 0, 0))
            check(name + '/positive_floor_has_cost', best > moments[()])
        if name == 'nonmyopic_continuation':
            check(name + '/root_continues_for_future', choices[0] == 1 and moments[()] < moments[((1, -1),)])
        summaries.append({'fixture': name, 'exact_minimum': h.encode_q(best),
                          'oracle_interval': outcome.as_json(), 'minimizing_vertices': list(choices),
                          'enumerated_policy_count': 243})
    check('exp/zero', h.exp_bounds(F(0)) == h.Interval(F(1), F(1)))
    check('log/one', h.log_bounds(F(1)) == h.Interval(F(0), F(0)))
    for value in [F(1, 2000), F(1, 8), F(1), F(4), F(16)]:
        positive, negative = h.exp_bounds(value), h.exp_bounds(-value)
        check('exp/reciprocal/' + str(value), positive.lo*negative.lo <= 1 <= positive.hi*negative.hi)
        check('log_exp/inverse/' + str(value), h.log_bounds(positive.lo).lo <= value <= h.log_bounds(positive.hi).hi)
        check('exp/log_inverse/' + str(value), h.log_bounds(negative.lo).lo <= -value <= h.log_bounds(negative.hi).hi)
    check('log/negative_sign', h.log_bounds(F(1, 2)).hi < 0)
    check('exp/known_e_bounds', F(8, 3) < h.exp_bounds(F(1)).lo < h.exp_bounds(F(1)).hi < 3)
    delta = F(1, 2000)
    rows = [{'net': {p: base-delta for p in h.PATHS}, 'plus': plus,
             'static_net': base, 'extra_fee': fee}
            for base, fee in [(F(3, 4), F(3, 2000)), (F(1, 2), F(1, 500))]]
    result = h.compare_two_rows(rows)
    gap = result['relaxed_CE_minus_static_CE']
    lo, hi = h.decode_q(gap['lower']), h.decode_q(gap['upper'])
    check('constant_cost/exact_translation', lo <= -delta <= hi)
    check('constant_cost/narrow', hi-lo < F(1, 10**24))
    check('constant_cost/strict_negative_conclusion', result['conclusion'] == 'all_ideal_actor72_policies_strictly_worse_than_same_owner_static')
    invalid = []
    invalid.append(('missing_terminal', lambda: h.relaxed_row({}, plus)))
    invalid.append(('missing_probability', lambda: h.relaxed_row({p: h.Interval(F(1), F(1)) for p in h.PATHS}, {})))
    bad = dict(plus); bad[h.INNOVATIONS[0]] = F(-1, 10)
    invalid.append(('negative_probability', lambda: h.relaxed_row({p: h.Interval(F(1), F(1)) for p in h.PATHS}, bad)))
    invalid.append(('invalid_floor', lambda: h.relaxed_row({p: h.Interval(F(1), F(1)) for p in h.PATHS}, plus, floor=F(1, 2))))
    for name, function in invalid:
        caught = False
        try:
            function()
        except ValueError:
            caught = True
        check('reject/' + name, caught)
    return {'schema': 'ndu.hard-payoff.oracle.synthetic-verification.v1', 'status': 'PASSED',
            'checks': len(checks), 'explicit_policy_vertex_evaluations': 729,
            'enumeration': summaries, 'constant_fee_translation': gap,
            'synthetic_only': True, 'model_target_codec_native_calls': 0,
            'actual_G_or_C_cache_read': False, 'wall_seconds': time.monotonic()-started}


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    try:
        report = run()
        (root / 'SYNTHETIC_VERIFICATION.json').write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
        print(json.dumps({'status': report['status'], 'checks': report['checks'],
                          'vertex_evaluations': report['explicit_policy_vertex_evaluations'],
                          'wall_seconds': report['wall_seconds']}))
    finally:
        (root / 'SYNTHETIC_CHECKS.json').write_text(json.dumps(checks, indent=2, sort_keys=True)+'\n')
