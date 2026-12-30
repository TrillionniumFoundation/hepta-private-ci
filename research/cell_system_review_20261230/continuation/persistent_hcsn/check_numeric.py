"""Independent Decimal closed-form checks for the Q56 renewal profile.

The integer mirror checks the numerical design; Rust golden tests separately
exercise the shipped implementation. This script performs no model inference.
"""

from decimal import Decimal as D, localcontext
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import random
import sys
import time

S = 1 << 56
Q = 1 << 24


def trunc(n, d):
    return (abs(n) // d) * (-1 if n < 0 else 1)


def expq(x):
    squarings = 0
    while x > S // 8:
        x //= 2
        squarings += 1
    term = result = S
    for k in range(1, 15):
        term = term * x // (S * k)
        result += term if k % 2 == 0 else -term
    for _ in range(squarings):
        result = result * result // S
    assert 0 <= result <= S
    return result


def integer_channels(drive):
    x = 33 * S // 40 - (drive << 32)
    if x < 0:
        return [0, S, S - 3 * expq(-2*x) // 8]
    mul = lambda a, b: trunc(a*b, S)
    a, u, w = 469*S//2474, 2944*S//11133, 640*S//3711
    z = expq(x)
    zz, gap = mul(z, z), S-z
    call = mul(mul(gap, gap), mul(a, 2*S+z)+mul(u, 3*S+2*z+zz))
    call += mul(w, mul(x, mul(zz, zz))-gap)
    put = mul(S+3*x, expq(3*x))
    hit = mul(5*S//8+x//2, expq(2*x))
    return [min(S, max(0, v)) for v in [call, put, hit]]


def integer_flow(state, rates, duration):
    c, p, h = rates
    z = (duration << 32)*3//2
    weight, remaining = expq(z), S
    boundary, ready = state
    sums = [0, 0]
    capped = 0
    for k in range(24):
        used = min(weight, remaining)
        capped += weight-used
        sums[0] += used*boundary
        sums[1] += used*ready
        remaining -= used
        boundary, ready = (
            (16*S*boundary+(3*c+9*p)*S+4*h*ready)//(32*S),
            (2*(S-h)*ready+S*S)//(3*S),
        )
        weight = weight*z//(S*(k+1))
        assert 0 <= boundary <= S and 0 <= ready <= S
    result = [(sums[0]+remaining*boundary)//S, (sums[1]+remaining*ready)//S]
    return result, capped


def true_channels(drive):
    x = D(33)/40-D(drive)/Q
    if x < 0:
        return [D(0), D(1), D(1)-D(3)/8*(2*x).exp()]
    z = (-x).exp()
    a, u, w = D(469)/2474, D(2944)/11133, D(640)/3711
    c = 1-(3*a+4*u-w)*z+a*z**3+(u+w*x)*z**4
    return [c, (1+3*x)*(-3*x).exp(), (D(5)/8+x/2)*(-2*x).exp()]


def true_flow(state, rates, duration):
    boundary, ready = [D(v)/S for v in state]
    c, p, h = rates
    dt = D(duration)/Q
    lam, mu = D('0.5')+h, D('0.75')
    equilibrium = D('0.5')/lam
    fixed = (3*c+9*p)/16+h*equilibrium/4
    da, db = (-lam*dt).exp(), (-mu*dt).exp()
    integral = dt*db if lam == mu else (db-da)/(lam-mu)
    return [db*boundary+(1-db)*fixed+D(3)*h/16*integral*(ready-equilibrium),
            equilibrium+(ready-equilibrium)*da]


def main():
    dest = Path(sys.argv[1]); dest.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    rng = random.Random(613934)
    runs, golden = [], []
    max_error = D(0)
    max_rate_error = D(0)
    cap_events = 0
    with localcontext() as context:
        context.prec = 90
        drives = [-8*Q, -Q, 0, 1, 33*Q//40-1, 33*Q//40, 33*Q//40+1, Q, 8*Q]
        for i in range(320):
            drive = drives[i % len(drives)] if i < 90 else rng.randint(-8*Q, 8*Q)
            dt = [1, Q//20, Q//2, Q][i % 4] if i < 90 else rng.randint(1, Q)
            state = [([0, S//2, S][i % 3]), ([S, 0, S//2][i % 3])] if i < 90 else [rng.randint(0, S), rng.randint(0, S)]
            rates = integer_channels(drive)
            real_rates = true_channels(drive)
            rate_error = max(abs(D(x)/S-y) for x,y in zip(rates, real_rates))
            max_rate_error = max(max_rate_error, rate_error)
            actual, cap = integer_flow(state, rates, dt)
            expected = true_flow(state, real_rates, dt)
            err = max(abs(D(x)/S-y) for x,y in zip(actual, expected))
            assert err < D(2)**-36
            cap_events += bool(cap)
            max_error = max(max_error, err)
            case = dict(drive_q24=drive, duration_q24=dt, state_q56=state,
                        expected_q56=[int(v*S) for v in expected], actual_q56=actual,
                        absolute_error=str(err), capped_weight_units=cap)
            runs.append(case)
            if i < 18: golden.append(case)
        endpoints = []
        for h in [0, S//4, S]:
            for dt in [1, Q]:
                for state in [[0, 0], [0, S], [S, 0], [S, S]]:
                    rates = [S//3, 2*S//3, h]
                    actual, cap = integer_flow(state, rates, dt)
                    expected = true_flow(state, [D(v)/S for v in rates], dt)
                    err = max(abs(D(x)/S-y) for x,y in zip(actual, expected))
                    assert err < D(2)**-36
                    endpoints.append(dict(state_q56=state, rates_q56=rates, duration_q24=dt,
                                          expected_q56=[int(v*S) for v in expected],
                                          actual_q56=actual, absolute_error=str(err)))
                    max_error = max(max_error, err)
        # Algebraic error constants documented in NUMERICS.md. This tests the
        # rational inequalities, not a sample-based replacement for the proof.
        epsilon = F(1,S)
        taylor = F(1,8)**15/math.factorial(15)
        assert taylor < epsilon
        poisson_tail = F(3,2)**25/math.factorial(25)/(1-F(3,52))
        assert poisson_tail < epsilon
        assert F(300000+200465,S) < F(1,2**36)
        result = dict(decimal_precision=90, coupled_cases=len(runs), endpoint_cases=len(endpoints),
                      max_absolute_state_error=str(max_error), max_absolute_rate_error=str(max_rate_error),
                      global_per_step_bound='2^-36', capped_cases=cap_events,
                      poisson_tail_bound=str(poisson_tail), taylor_tail_bound=str(taylor),
                      elapsed_seconds=time.perf_counter()-started,
                      rust_executed=False, model_forward_calls=0, native_calls=0)
    for name, data in [('RESULT.json',result),('CASES.json',runs),('GOLDEN.json',golden),('ENDPOINTS.json',endpoints)]:
        (dest/name).write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
