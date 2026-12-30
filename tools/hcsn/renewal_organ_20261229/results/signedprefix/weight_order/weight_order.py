"""Separate deterministic sensitivity proof, only pre-aggregated counts.
Run without arguments or pass the pinned aggregate JSON for verification.
"""
from pathlib import Path
import sys, hashlib, json
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from signed_prefix import (F, N, BETA, C, D_NEG, S, rank_plan, compare,
                           risk_test, require, outward_ticks, floor_at, ceil_at)

SOURCE_SHA256 = '12c6667652b7c57460ac40d487d42518247e892d01080df475665d1d451ac1f1'
COUNTS = {'guard4': {'joint': (152, 175), 'exact': (150, 180)},
          'open4': {'joint': (150, 187), 'exact': (149, 189)}}
OLD, NEW = 173, 211
ZERO = (0,) * N


def check_source(path):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SOURCE_SHA256, 'wrong summary')
    table = json.loads(raw)['arms']
    for name in COUNTS:
        for field, pair in dict(COUNTS[name], n=(OLD, NEW)).items():
            require(tuple(table[name][k][field] for k in ('old', 'additional')) == pair,
                    'wrong aggregate split')
            require(sum(pair) == table[name]['all'][field], 'inconsistent totals')


def plan(name, field, w, fees=ZERO):
    if w is None:
        x, y = 1, 0  # old-only limiting distribution
    else:
        require(type(w) in (int, F) and w >= 0, 'use a nonnegative rational')
        x, y = w.numerator, w.denominator
    old, new = COUNTS[name][field]
    return rank_plan(OLD*x + NEW*y, [old*x + new*y], [1], fees)


def policy(w, g_fee=ZERO, o_fee=ZERO):
    out = {}
    for field in ('joint', 'exact'):
        a = plan('open4', field, w, o_fee)
        b = plan('guard4', field, w, g_fee)
        c = compare(a, b)
        out[field] = dict(sign=c['sign'], gap_ticks=outward_ticks(c['gap']))
    return out


def cutoff(field, w):
    """Greatest *signed* integer last-slot fee difference for strict gain.
    This mathematical cutoff need not be an admissible fee on that slot."""
    old, new = plan('open4', field, w), plan('guard4', field, w)
    lo, hi = -S, S
    def test(k):
        return risk_test(old, new, F(k, S))
    require(test(lo) > 0 and test(hi) <= 0, 'initial bracket')
    while lo+1 < hi:
        m = (lo+hi)//2
        if test(m) > 0:
            lo = m
        else:
            hi = m
    require(test(lo) > 0 and test(lo+1) <= 0, 'strict threshold')
    return lo


def ratio_bounds():
    # All hit proportions lie in [p_lo, p_hi]. Phi(p) is convex.
    p = [F(n, m) for arm in COUNTS.values() for nums in arm.values()
         for n, m in zip(nums, (OLD, NEW))]
    lo, hi = min(p), max(p)
    require(lo > F(1, 2), 'probability range')
    # sqrt(1+v) <= 1+v/2 gives a lower derivative bound. sqrt >= 1
    # gives an upper one. Terminal |V8| <= 1-lo+BETA/8. For k prior
    # iterations accumulated cost is <= k/32 and g(0)=0, g is contracting.
    s = 1+BETA*(2*lo-1)/(2+lo*(1-lo))
    t = 1+BETA*(2*hi-1)/2
    from signed_prefix import RHO, LAMBDA, R
    for k in range(1, N+1):
        s *= D_NEG
        t *= 1/(1+RHO-LAMBDA*(1-lo+BETA/8+k*R))
    require(0 < s <= t and t/s < F(21, 20), 'unexpected sensitivity')
    return s, t


def common_bounds():
    # Curvature estimate for any one fixed price vector, compared
    # across the four observed proportions. Positive curvature comes
    # from the Bernoulli risk transform and is diminished by g.
    from signed_prefix import LAMBDA
    phi_max = 1+BETA/2
    eta = (BETA/(F(9, 8)*phi_max) -
           N*LAMBDA*C*C*phi_max)
    require(eta > 0, 'positive curvature')
    # Equal prices imply D(3)<0. For w>=3 the span in p is 7/(173w+211).
    rhi = 1+5*BETA*7/(4*(3*OLD+NEW))
    upper = (5-2*rhi)/(2-rhi)
    require(3 < upper < F(301,100), 'close crossover')
    # At that root the two disjoint secant intervals have a gap
    # (14-3w)/(173w+211). Lower-bound its distance at upper.
    rlo = 1+eta*(14-3*upper)/(OLD*upper+NEW)
    lower = (5-2*rlo)/(2-rlo)
    require(3 < lower < upper, 'common-price crossover enclosure')
    return lower, upper, eta


def enclose(q):
    return [int(floor_at(q, 10**9)*10**9), int(ceil_at(q, 10**9)*10**9)]


def main():
    if len(sys.argv) > 1:
        require(len(sys.argv) == 2, 'pass at most one pinned aggregate file')
        check_source(sys.argv[1])
    s, t = ratio_bounds()
    r = t/s
    j, e = 'joint', 'exact'
    der = {name: {field: a*NEW-b*OLD for field, (a, b) in values.items()}
           for name, values in COUNTS.items()}
    require(der == {'guard4': {j: 1797, e: 510}, 'open4': {j: -701, e: -1258}},
            'hit derivatives')
    require((1797+701)*s > (510+1258)*t, 'increasing difference')
    low, high = (5*r-2)/(2*r-1), (5-2*r)/(2-r)
    require(F(5, 2) < low <= high < 4, 'crossover enclosure')
    cl, ch, eta = common_bounds()
    eps = F(1, 10**9)
    rows = {}
    for w in (0, 1, 6-eps, 6, 6+eps, 7, 9-eps, 9, 9+eps, 10, None):
        report = policy(w)
        lim = w is None
        for field, x in ((j, 6), (e, 9)):
            expected = 1 if lim else (w > x) - (w < x)
            require(report[field]['sign'] == expected, 'equal-fee sign')
            report[field]['max_strict_signed_last_tick'] = cutoff(field, w)
        rows['old_limit' if lim else str(w)] = report
    check = {}
    for w, g, o, signs in ((10, S//1000, 0, (1, -1)), (1, 0, S//40, (-1, 1)),
                          (None, S//50, 0, (-1, -1))):
        values = policy(w, ZERO[:-1]+(g,), ZERO[:-1]+(o,))
        require(tuple(values[f]['sign'] for f in (j, e)) == signs, 'price example')
        check[str(w) if w is not None else 'old_limit'] = dict(
            guard_last_tick=g, open_last_tick=o, results=values)
    print(json.dumps(dict(source=SOURCE_SHA256, counts=COUNTS, old=OLD,
         additional=NEW, p_derivative_numerators=der, scale=10**9,
         lower_sensitivity=enclose(s), upper_sensitivity=enclose(t),
         upper_ratio=enclose(r), crossover=[enclose(low)[0], enclose(high)[1]],
         same_price_crossover=[enclose(cl)[0], enclose(ch)[1]],
         log_derivative_lower=enclose(eta),
         equal_fees=rows, price_examples=check,
         claim='frozen weighted frequencies only; no empirical charge inferred',
         execution_authorized=False), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
