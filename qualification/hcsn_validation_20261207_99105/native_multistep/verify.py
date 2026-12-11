"""Exact Fraction checks for population resolvents and two-step mixing.

This independently constructs matrices; it does not import the Rust port,
the original experiment, NumPy, or any retained proof checker.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import time


def identity(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def product(a, b):
    return [[sum((x * y for x, y in zip(row, col)), F(0))
             for col in zip(*b)] for row in a]


def inverse(a):
    n = len(a)
    work = [row[:] + extra for row, extra in zip(a, identity(n))]
    for j in range(n):
        pivot = next(i for i in range(j, n) if work[i][j])
        work[j], work[pivot] = work[pivot], work[j]
        scale = work[j][j]
        work[j] = [v / scale for v in work[j]]
        for i in range(n):
            if i != j:
                factor = work[i][j]
                work[i] = [v - factor * w for v, w in zip(work[i], work[j])]
    result = [row[n:] for row in work]
    assert product(a, result) == identity(n)
    return result


def transition(h, up, down, reset):
    n = len(up)
    k = identity(n)
    for j in range(n):
        k[j][j] += h * (up[j] + down[j])
        if j + 1 < n:
            k[j + 1][j] -= h * up[j]
        if j:
            k[j - 1][j] -= h * down[j]
    r = inverse(k)
    t = [[F(0) for _ in range(n + 2)] for _ in range(n + 2)]
    for i in range(n):
        t[i][:n] = r[i]
        t[i][n] = reset[i]
    t[n][n + 1] = F(1)
    for j in range(n):
        t[n + 1][j] = h * down[0] * r[0][j]
    assert all(v >= 0 for row in t for v in row)
    assert all(sum(col, F(0)) == 1 for col in zip(*t))
    return r, t


def dobrushin(t):
    columns = list(zip(*t))
    return max(sum((abs(x - y) for x, y in zip(a, b)), F(0)) / 2
               for a in columns for b in columns)


def number(v):
    return {'numerator': str(v.numerator), 'denominator': str(v.denominator),
            'approx': float(v)}


def case(n, h):
    reset = [F(0)] * n
    if n == 26:
        reset[2], reset[7], reset[12] = F(1, 4), F(1, 2), F(1, 4)
    else:
        reset[n // 2] = F(1)
    up1 = [F(1)] * (n - 1) + [F(0)]
    down1 = [F(2)] * n
    up2 = [F(3, 2)] * (n - 1) + [F(0)]
    down2 = [F(5, 2)] * n
    lam = min(up1[:-1] + down1 + up2[:-1] + down2)
    nu = max(u + d for up, down in ((up1, down1), (up2, down2))
             for u, d in zip(up, down))
    den = 1 + h * nu
    r1, t1 = transition(h, up1, down1, reset)
    r2, t2 = transition(h, up2, down2, reset)
    lower = [[(h * lam) ** abs(i - j) / den ** (abs(i - j) + 1)
              for j in range(n)] for i in range(n)]
    checks = 0
    for r in (r1, r2):
        for i in range(n):
            for j in range(n):
                assert r[i][j] >= lower[i][j] > 0
                checks += 1
    s = product(t2, t1)
    epsilons = []
    for k in range(n):
        if reset[k]:
            eps = min(min(lower[k]) / den, reset[k] / den, reset[k])
            assert all(v >= eps for v in s[k])
            epsilons.append((eps, k))
    eps, row = max(epsilons)
    tau1, tau2 = dobrushin(t1), dobrushin(s)
    common = sum((min(row) for row in s), F(0))
    assert tau1 == 1
    assert tau2 <= 1 - common <= 1 - eps < 1
    zero = [F(0)] * n
    _, tz = transition(h, zero, zero, reset)
    power = identity(n + 2)
    zero_checks = []
    for m in range(1, 9):
        power = product(tz, power)
        if m in (1, 2, 8):
            assert dobrushin(power) == 1
            zero_checks.append(m)
    return {'grid': n, 'step': number(h), 'rate_lower': number(lam),
            'exit_rate_upper': number(nu), 'resolvent_entry_checks': checks,
            'reset_common_row': row, 'path_epsilon': number(eps),
            'exact_common_mass': number(common), 'one_step_tau': number(tau1),
            'two_step_tau': number(tau2), 'zero_rate_no_contraction_steps': zero_checks}


def main():
    began = time.perf_counter()
    cases = [case(3, F(1, 4)), case(6, F(1, 40)),
             case(26, F(13421773, 2**29))]
    out = {'schema': 'hepta.hcsn.two-step-mixing.fraction-check.v1',
           'passed': True, 'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           'python': platform.python_version(), 'arithmetic': 'exact Python Fraction',
           'cases': cases, 'elapsed_seconds': time.perf_counter() - began,
           'scope': 'Exact reference-kernel examples; no floating-point execution, feedback stability, training or generalization claim.'}
    target = Path(__file__).with_name('RESULTS.json')
    with target.open('x') as stream:
        json.dump(out, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({'passed': True, 'cases': len(cases),
                      'resolvent_entry_checks': sum(c['resolvent_entry_checks'] for c in cases),
                      'elapsed_seconds': out['elapsed_seconds'], 'result': str(target)}))


if __name__ == '__main__':
    main()
