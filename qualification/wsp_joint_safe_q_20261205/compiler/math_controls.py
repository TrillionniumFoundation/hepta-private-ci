"""Fixed exact arithmetic controls; no benchmark input, model or optimizer."""
from fractions import Fraction as Q
import json
import time

import joint_ndu as j
import independent_ndu as n


def main():
    started = time.perf_counter()
    checks = []
    assert n.round_fee(Q(1, 2*n.S)) == 0
    assert n.round_fee(Q(3, 2*n.S)) == 2
    checks.append('actual_Q32_half_ties_to_even')
    for a in n.TERMINAL:
        for bit in (0, 1):
            assert n.realized(a, 2*n.S, bit) == -1
    checks.append('all_terminal_rewards_saturate_at_2S')
    rows = [
        {'state': {'tick': 0}, 'baseline_action': 1, 'legal': [True, True, False, False, False, False]},
        {'state': {'tick': 1}, 'baseline_action': 4, 'legal': [True, False, False, False, True, True]},
        {'state': {'tick': 1}, 'baseline_action': 4, 'legal': [True, False, False, False, True, True]},
    ]
    edges = [{1: [(1, 0, (Q(9, 16),)*2), (2, n.S//2, (Q(7, 16),)*2)], 2: [], 3: []},
             {1: [], 2: [], 3: []}, {1: [], 2: [], 3: []}]
    endpoints = [(Q(1, 2),)*2, (Q(0),)*2, (Q(1),)*2]
    domain = j.closure(rows, edges, float('inf'))
    assert domain == {(0, 0), (1, 0), (2, 0), (2, n.S//2)}
    baseline = j.baseline_values(rows, endpoints, edges, domain, float('inf'))
    assert baseline[0, 0] == (Q(1, 8),)*2
    assert Q(9, 16)-Q(7, 16)*Q(3, 2) == -Q(3, 32)
    assert j.advantage(rows, endpoints, edges, baseline, 0, 0, 0) == (-Q(1, 8),)*2
    checks.append('linear_positive_STOP_can_be_clipped_NDU_negative')
    for i, cost in domain:
        assert j.advantage(rows, endpoints, edges, baseline, i, cost, rows[i]['baseline_action']) == (0, 0)
    checks.append('baseline_action_exact_zero_without_interval_subtraction')
    records, root, digest, counts = j.summarize(rows, endpoints, edges, domain, baseline, float('inf'))
    assert records[0]['actions']['0']['first_certified_negative']['cost'] == 0
    assert not records[0]['actions']['0']['all_closed_costs_safe']
    assert root['0'] == ['-1/8', '-1/8'] and counts['action_contexts'] == 11
    assert len(digest) == 64
    checks.append('complete_cost_summary_and_rejection_witness')
    print(json.dumps({'status': 'PASS', 'checks': checks, 'benchmark_inputs_read': 0,
                      'model_calls': 0, 'optimizer_calls': 0, 'new_draws': 0,
                      'wall_seconds': time.perf_counter()-started}, sort_keys=True))


if __name__ == '__main__':
    main()
