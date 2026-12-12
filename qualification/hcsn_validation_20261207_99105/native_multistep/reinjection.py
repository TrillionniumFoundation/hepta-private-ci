"""Exact stationary-rate comparison for two distinct reset schedules."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import time

from verify import identity, inverse, product, number


def mv(a, v):
    return [sum((x * y for x, y in zip(row, v)), F(0)) for row in a]


def generator(n):
    q = [[F(0)] * n for _ in range(n)]
    up = [F(1)] * (n - 1) + [F(0)]
    down = [F(2)] * n
    for j in range(n):
        q[j][j] = -(up[j] + down[j])
        if j:
            q[j - 1][j] = down[j]
        if j + 1 < n:
            q[j + 1][j] = up[j]
    return q, down[0]


def kernel(q, d0, reset, h, length, before):
    n = len(reset)
    k = [[F(i == j) - h * q[i][j] for j in range(n)] for i in range(n)]
    r = inverse(k)
    column = mv(r, reset) if before else reset
    t = [[F(0)] * (n + length) for _ in range(n + length)]
    for i in range(n):
        t[i][:n] = r[i]
        t[i][n] = column[i]
    for j in range(length - 1):
        t[n + j][n + j + 1] = F(1)
    for j in range(n):
        t[-1][j] = h * d0 * r[0][j]
    if before:
        t[-1][n] = h * d0 * column[0]
    assert all(x >= 0 for row in t for x in row)
    assert all(sum(col, F(0)) == 1 for col in zip(*t))
    return t, r


def stationary(t):
    n = len(t)
    equations = [[F(i == j) - t[i][j] for j in range(n)] for i in range(n)]
    equations[-1] = [F(1)] * n
    rhs = [F(0)] * (n - 1) + [F(1)]
    state = mv(inverse(equations), rhs)
    assert all(x >= 0 for x in state)
    assert sum(state, F(0)) == 1
    assert mv(t, state) == state
    return state


def case(n, h, length):
    q, d0 = generator(n)
    reset = [F(0)] * n
    if n == 26:
        reset[2], reset[7], reset[12] = F(1, 4), F(1, 2), F(1, 4)
    else:
        reset[n // 2] = F(1)
    mean = sum(mv(inverse([[-v for v in row] for row in q]), reset), F(0))
    rows = {}
    for name, before in [('original_post_solve', False), ('candidate_pre_solve', True)]:
        t, r = kernel(q, d0, reset, h, length, before)
        state = stationary(t)
        event_per_tick = state[-1]
        rate = event_per_tick / h
        expected = 1 / (mean + length * h + (0 if before else h))
        assert rate == expected
        assert state[n:] == [event_per_tick] * length
        rows[name] = {'stationary_rate': number(rate),
                      'stationary_event_per_tick': number(event_per_tick),
                      'event_rate_formula_exact': True,
                      'nonnegative_column_stochastic': True,
                      'stationary_full_equations_exact': True,
                      'minimum_repeat_spacing': number(h * (length if before else length + 1))}
    tfull, rfull = kernel(q, d0, reset, h, length, True)
    thalf, rhalf = kernel(q, d0, reset, h / 2, 2 * length, True)
    # No returned escape mass can reach active in this initial comparison.
    full = mv(rfull, reset)
    half = mv(rhalf, mv(rhalf, reset))
    defect = sum((abs(a - b) for a, b in zip(full, half)), F(0)) / 2
    assert defect > 0
    assert product(rfull, identity(n)) != product(rhalf, rhalf)
    return {'grid': n, 'h': number(h), 'queue_length': length,
            'nominal_delay': number(length * h), 'mean_killed_first_hit': number(mean),
            'candidate_wait_under_step_end_accounting': number((length - 1) * h),
            'active_transient_partition_defect_half_l1': number(defect), 'schemes': rows}


def main():
    started = time.perf_counter()
    cases = [case(4, F(1, 20 * length), length) for length in (1, 2, 4, 8)]
    cases.append(case(26, F(13421773, 2**29), 2))
    result = {'schema': 'hepta.hcsn.reinjection-order.exact-stationary.v1',
              'passed': True, 'python': platform.python_version(),
              'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'helper_sha256': hashlib.sha256(Path(__file__).with_name('verify.py').read_bytes()).hexdigest(),
              'arithmetic': 'exact Python Fraction', 'cases': cases,
              'elapsed_seconds': time.perf_counter() - started,
              'original_training_kernel_changed': False,
              'continuous_deterministic_delay_exact': False,
              'full_transient_semigroup_exact': False,
              'new_native_or_float_gradient_execution': False}
    out = Path(__file__).with_name('REINJECTION_RESULTS.json')
    with out.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({'passed': True, 'cases': len(cases),
                      'elapsed_seconds': result['elapsed_seconds'], 'result': str(out)}))


if __name__ == '__main__':
    main()
