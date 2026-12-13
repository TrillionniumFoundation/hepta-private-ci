#!/usr/bin/env python3
"""Small arithmetic/software controls; no benchmark graph or model is read."""
from fractions import Fraction as Q
import json
from pathlib import Path
import time

import envelope as e


def run():
    checks = 0
    def check(value):
        nonlocal checks
        if not value:
            raise AssertionError('control ' + str(checks + 1))
        checks += 1

    S = e.S
    endpoint = (Q(1, 2), Q(1, 2))
    check(e.f.terminal_value(endpoint, 5, 3*S//4) == (Q(-3, 8), Q(-3, 8)))
    check(Q(-3, 8) != max(Q(-1), Q(0)-Q(3, 4)))
    check(e.f.round_fee(Q(1, 2*S)) == 0)
    check(e.f.round_fee(Q(3, 2*S)) == 2)
    check(e.f.expectation([(Q(0), Q(1)), (Q(0), Q(1))],
                          [(Q(-1), Q(-1)), (Q(1), Q(1))]) == (Q(-1), Q(1)))
    check(e.f.expectation([(Q(1, 4), Q(1, 2)), (Q(1, 2), Q(3, 4))],
                          [(Q(0), Q(0)), (Q(1), Q(1))]) == (Q(1, 2), Q(3, 4)))
    rows = [{'state': {'tick': 0}, 'legal': [True, False, False, False, True, True]}]
    edges = [{1: [], 2: [], 3: []}]
    deadline = time.monotonic() + 10
    opt, base, choice, bounds = e.solve_world(rows, [(Q(0), Q(1))], edges, [(5, 5)], {(0, 0)}, deadline)
    check(choice[0, 0] == 0)
    check(opt[0, 0] == (Q(0), Q(1)))
    check(base[0, 0] == (Q(-1), Q(1)))
    check(e.optimum_gap(opt[0, 0], base[0, 0]) == (Q(0), Q(2)))
    check(opt[0, 0][0] - base[0, 0][1] == -1)
    check(e.f.terminal_value((Q(1), Q(1)), 5, 2*S) == (Q(-1), Q(-1)))
    opt2, _, choice2, _ = e.solve_world(rows, [endpoint], edges, [(5, 5)], {(0, 0)}, deadline)
    check(opt2[0, 0] == (Q(0), Q(0)) and choice2[0, 0] == 0)

    rows = [
        {'state': {'tick': 0}, 'legal': [True, True, False, False, True, True]},
        {'state': {'tick': 1}, 'legal': [True, False, False, False, True, True]},
        {'state': {'tick': 1}, 'legal': [True, False, False, False, True, True]},
    ]
    endpoints = [(Q(3,4), Q(3,4)), (Q(1), Q(1)), (Q(0), Q(0))]
    fee = 3*S//8
    edges = [{1: [(1, fee, (Q(3,4), Q(3,4))), (2, fee, (Q(1,4), Q(1,4)))], 2: [], 3: []},
             {1: [], 2: [], 3: []}, {1: [], 2: [], 3: []}]
    closed = e.closure(rows, edges, 99, deadline)
    check(closed == {(0,0), (1,0), (2,0), (1,fee), (2,fee)})
    check((1,0) in closed and (2,0) in closed)
    domain = closed | {(0,3*S//4), (1,3*S//4+fee), (2,3*S//4+fee)}
    opt, base, choice, bounds = e.solve_world(rows, endpoints, edges, [(5,5),(5,5),(4,4)], domain, deadline)
    check(opt[0,0] == (Q(5,8), Q(5,8)) and choice[0,0] == 1)
    check(opt[0,3*S//4] == (Q(-1,16), Q(-1,16)) and choice[0,3*S//4] == 5)
    check(base[0,0] == (Q(1,2), Q(1,2)))
    d = e.diagnostics(0, [0,3*S//4], choice, bounds)
    check(d['lower_action_varies_with_cost'] and d['strict_incompatible_cost_pairs'] == 1)
    check([x['action'] for x in d['first_lexicographic_strict_incompatible_pair']] == [1,5])
    bad_rows = [{'state': {'tick': 0}, 'legal': [True, True, False, False, True, True]}]
    try:
        e.closure(bad_rows, [{1: [], 2: [], 3: []}], 99, deadline)
    except ValueError:
        check(True)
    else:
        check(False)
    return {'status': 'PASS', 'checks': checks, 'benchmark_graphs_read': 0,
            'model_forwards': 0, 'gradient_steps': 0, 'LP_calls': 0, 'new_draws': 0,
            'scope': 'synthetic arithmetic and software controls, not quality experiments'}


if __name__ == '__main__':
    result = run()
    target = Path(__file__).with_name('CONTROL_RESULT.json')
    with target.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps(result, sort_keys=True))
