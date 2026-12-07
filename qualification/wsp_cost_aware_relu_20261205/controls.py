"""Deterministic arithmetic controls, not substitute benchmark evidence."""
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import time

import cpwl


def main():
    start = time.perf_counter()
    limits = {'scientific_cpu_seconds': 5, 'scientific_wall_seconds': 10,
              'rational_bits': 4096, 'curve_segments': 8192,
              'generated_segments': 250000, 'candidate_intervals': 1000000}
    b = cpwl.Budget(limits)
    a = cpwl.terminal((Q(3, 5), Q(3, 5)), 5, 'lower', b)
    later = cpwl.shifted(cpwl.terminal((Q(9, 10), Q(9, 10)), 5, 'lower', b), Q(1, 5), b)
    value = cpwl.maximum([a, later], b)
    assert value.knots == (Q(0), Q(7, 5), Q(2))
    assert cpwl.hinges(value, b) == [(Q(7, 5), Q(3, 10)), (Q(2), Q(3, 5))]
    assert cpwl.policy_partition({4: a, 1: later}, b)['open_cells'] == [
        ['0', '7/5', 1], ['7/5', '2', 4]]
    low = cpwl.expectation([a, later], [(Q(1, 4), Q(3, 4))] * 2, False, b)
    high = cpwl.expectation([a, later], [(Q(1, 4), Q(3, 4))] * 2, True, b)
    assert any(weight < 0 for _, weight in cpwl.hinges(low, b))
    checks = 5
    # Independently enumerate both vertices of this two-branch box-simplex.
    for curve, maximize in [(low, False), (high, True)]:
        costs = set(curve.knots) | {Q(3), Q(10)}
        costs.update((left + right) / 2 for left, right, _, _ in curve.rows)
        hs = cpwl.hinges(curve, b)
        for c in sorted(costs):
            vertices = [p * a.value(c) + (1-p) * later.value(c) for p in (Q(1, 4), Q(3, 4))]
            expected = max(vertices) if maximize else min(vertices)
            assert curve.value(c) == expected
            assert -1 + sum(w * max(k-c, Q(0)) for k, w in hs) == expected
            checks += 2
    assert cpwl.width(low, high, b)[0] >= 0
    checks += 1
    try:
        cpwl.greedy([(Q(3, 4), Q(1)), (Q(3, 4), Q(1))], [Q(0), Q(1)], False)
    except ValueError:
        checks += 1
    else:
        raise AssertionError('empty simplex was admitted')
    result = {'schema': 'hepta.cpwl-deterministic-arithmetic-controls.v1', 'status': 'PASS',
              'checks': checks, 'wall_seconds': time.perf_counter() - start,
              'controls_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'cpwl_source_sha256': hashlib.sha256(Path(cpwl.__file__).read_bytes()).hexdigest(),
              'actual_graph_compilations': 0, 'model_forwards': 0, 'new_draws': 0,
              'scope': 'fixed exact arithmetic controls only; actual TRAIN graph is separate'}
    out = Path(__file__).with_name('CONTROL_RESULT.json')
    with out.open('x') as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
