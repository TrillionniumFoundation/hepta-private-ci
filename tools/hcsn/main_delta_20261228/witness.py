"""Post-hoc integer verification of every positive paired screen in the frozen trial.

For each candidate witness t > max_i y_i, Jensen's inequality gives
ln(t-E_q y) >= sum p_i ln(t-y_i) - D(p||q).
We verify this sufficient condition with lower and upper integers for the
logarithms. The floating search may only pick witnesses, never accept one.
"""
import argparse
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np
from paired import SAMPLE, SEED, EPS, need, opportunities, read, support_arrays

Q = 10**18
TOL = 10**8  # 1e-10 times Q
U = 2**58
L = 10**24


@lru_cache(maxsize=20000)
def ln(x):
    """Enclose L*ln(x) for an exact positive integer using correctly-rounded Decimal.ln."""
    x = int(x)
    need(0 < x < 10**120, 'integer log profile')
    with localcontext() as c:
        c.prec = 38
        v = Decimal(x).ln()
        # Multiplication by an exact power of ten changes only the exponent.
        lo = int(v.next_minus().scaleb(24).to_integral_value(rounding=ROUND_FLOOR))
        hi = int(v.next_plus().scaleb(24).to_integral_value(rounding=ROUND_CEILING))
        return lo, hi


def ceil(n, d):
    return -(-n//d)


@lru_cache(maxsize=10000)
def fact(k):
    """Robbins lower/upper remainder bounds, with exact small factorial inputs."""
    k = int(k)
    need(0 <= k <= 3_000_000, 'factorial profile')
    if k <= 64:
        return ln(math.factorial(k))
    # 6.283185307179586476925286766 < 2pi < 6.283185307179586476925286767
    a = 6283185307179586476925286766
    low = ((2*k+1)*ln(k)[0] + ln(a)[0]-ln(10**27)[1])//2 - k*L
    high = ceil((2*k+1)*ln(k)[1] + ln(a+1)[1]-ln(10**27)[0], 2) - k*L
    return low + L//(12*k+1), high + ceil(L, 12*k)


def radius_upper(counts):
    """Return an integer >= n*L*r for a 1/2 prior, 160 rows and alpha=1/20."""
    k, n = len(counts), sum(counts)
    need(1 <= k <= 1024 and 1 <= n <= 1048576 and
         all(type(j) is int and j >= 0 for j in counts), 'count domain')
    # Product over i of (1/2)_(count_i), where (x)_j is the rising factorial.
    half = sum(fact(2*j)[0] - fact(j)[1] for j in counts) - n*ln(4)[1]
    b = k//2
    if k % 2 == 0:
        denom = fact(n+b-1)[1] - fact(b-1)[0]
    else:
        denom = (fact(2*(n+b))[1] - fact(n+b)[0] - fact(2*b)[0]
                 + fact(b)[1] - n*ln(4)[0])
    mle = sum(j*ln(j)[1] for j in counts if j) - n*ln(n)[0]
    result = ln(3200)[1] - half + denom + mle
    need(result > 0, 'confidence radius')
    return result


@lru_cache(maxsize=50000)
def exponential(numerator):
    """Enclose Q*exp(numerator/2^62). The input conversion is dyadically exact."""
    need(type(numerator) is int and -5*16*U <= numerator <= 6*16*U, 'moment range')
    with localcontext() as c:
        c.prec = 80
        x = Decimal(numerator * 5**62).scaleb(-62)
        c.prec = 32
        y = x.exp()
        return (int(y.next_minus().scaleb(18).to_integral_value(rounding=ROUND_FLOOR)),
                int(y.next_plus().scaleb(18).to_integral_value(rounding=ROUND_CEILING)))


def endpoint_bounds(hits, bill):
    """Exact integer upper levels with separate terms for the two sides of each chord."""
    endpoints = [[] for _ in range(32)]
    for (a,b),(fa,fb) in zip(hits.tolist(), bill.tolist(), strict=True):
        x = [exponential(fa*(16+i)-16*U*a) for i in range(17)]
        y = [exponential(fb*(16+i)-16*U*b) for i in range(17)]
        for i in range(16):
            upper_m = fb*fb*y[i+1][1] - fa*fa*x[i][0]
            extra = ceil(max(0, upper_m), 8*16**2*U**2)
            for j in (0,1):
                endpoints[i+16*j].append(x[i+j][1]-y[i+j][0]+extra)
    return endpoints


def witness(endpoint, counts, nr):
    """A pointwise upper level for every predeclared leaf, including unobserved ones."""
    need(len(counts) == len(endpoint) and all(type(v) is int for v in endpoint), 'support')
    top, low = max(endpoint), min(endpoint)
    if top < -TOL:
        return 'pointwise', None
    if top == low:
        return 'inconclusive', None
    # Candidate t chosen by an approximate search. Rejection is safe if no witness is found.
    step = max(top-low, 10**10)
    possible = np.exp2(np.arange(-18., 9., .5))*step
    gaps = np.asarray([float(top-v) for v in endpoint])
    scores = (np.log(possible[:,None]+gaps) @ counts
              - sum(counts)*np.log(possible + (top+TOL)))
    t = top + max(1, int(possible[np.argmax(scores)]))
    need(t > top and t+TOL > 0, 'strict separation')
    lower = sum(k*ln(t-v)[0] for k,v in zip(counts, endpoint, strict=True) if k)
    proof = lower - sum(counts)*ln(t+TOL)[1] - nr
    return ('positive' if proof > 0 else 'inconclusive'), t


def audit(closed, rows):
    rng = np.random.Generator(np.random.PCG64(SEED))
    data = read(closed)
    results = []
    total = positive = immediate = 0
    for line, key in zip(rows.read_text().splitlines(), opportunities(data), strict=True):
        rec = json.loads(line)
        kind, w, t, a, b = key
        need(tuple(rec[k] for k in ('kind','world','time','candidate','baseline')) == key, 'order')
        hits, price, truth, binding = support_arrays(data, w,t,a,b)
        need(binding == rec['support'], 'support identity')
        aggregate = np.zeros(len(truth), np.int64)
        previous = 0
        bounds = None
        for n, estimate in zip(SAMPLE, rec['estimates'], strict=True):
            aggregate += rng.multinomial(n-previous, truth)
            previous = n
            need(estimate['n'] == n and estimate['counts'] ==
                 sha256(aggregate.astype('<i8').tobytes()).hexdigest(), 'sample identity')
            if estimate['paired'] >= -EPS:
                continue
            if bounds is None:
                bounds = endpoint_bounds(hits, price)
            counts = aggregate.tolist()
            nr = radius_upper(counts)
            tests = [witness(entry, counts, nr) for entry in bounds]
            total += 1
            positive += int(all(status != 'inconclusive' for status, _ in tests))
            immediate += sum(status == 'pointwise' for status, _ in tests)
            results.append(dict(kind=kind, world=w, time=t, n=n, radius_upper=str(nr),
                                witness=[str(t) if status == 'positive' else status for status,t in tests]))
    return dict(denominator=L, payoff_scale=Q, endpoint_checks=32*total, pointwise=immediate,
                candidate_checks=total, all_endpoint_positive=positive, retained=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('closed', type=Path)
    parser.add_argument('rows', type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.closed, args.rows), sort_keys=True, allow_nan=False))

