"""Finite-population identification with a fixed charge per attempted review.

Unit is one hit; fees are q / 4 hits. k charges have been paid at look k.
All stopping and probability comparisons below are integral.
"""
import hashlib
from fractions import Fraction
from math import comb

FEES = (0, 1, 2, 3, 4, 8)


def hard(D, m, q, k):
    """Least x for 4(D - m + 2x) - qk > 0."""
    return (4 * (m - D) + q * k) // 8 + 1


def mass(m, K, k):
    """Yield (number of wins in sample, number of such subsets), high to low."""
    hi, lo = min(k, K), max(0, k - m + K)
    n = comb(K, hi) * comb(m - K, k - hi)
    for x in range(hi, lo - 1, -1):
        yield x, n
        if x > lo:
            n = n * x * (m - K - k + x) // ((K - x + 1) * (k - x + 1))


def critical(D, m, q, k):
    """One-sided exact level 1/20. Smaller x fails this test."""
    null = hard(D, m, q, k) - 1
    if null < 0:
        return 0
    if null >= m:
        return k + 1
    den = comb(m, k)
    s = 0
    for x, n in mass(m, null, k):
        s += n
        if 20 * s > den:
            return x + 1
    raise ArithmeticError("invalid tail")


def histogram(m, K, thresholds):
    """Count binary orderings by first crossing, including paths censored at m."""
    count = [0] * (m + 1)
    alive = {0: 1}
    for k in range(m + 1):
        if k in thresholds:
            for x in list(alive):
                if x >= thresholds[k]:
                    count[k] += alive.pop(x) * comb(m - k, K - x)
        if k == m:
            break
        new = {}
        for x, n in alive.items():
            if k - x < m - K:
                new[x] = new.get(x, 0) + n
            if x < K:
                new[x + 1] = new.get(x + 1, 0) + n
        alive = new
    assert sum(count) + sum(alive.values()) == comb(m, K)
    return count


def rounded(r):
    return float(f"{float(r):.15g}")


def summarize(m, pos, q, count, den, cap=None):
    """No detection by m incurs all m charges. Count valid and false claims separately."""
    if cap is None:
        cap = m
    ok = bad = paid = 0
    first_ok_95 = None
    for k, n in enumerate(count):
        if 4 * pos > q * k:
            ok += n
        else:
            bad += n
        if first_ok_95 is None and 20 * ok >= 19 * den:
            first_ok_95 = k
        paid += k * n
    paid += cap * (den - ok - bad)
    return dict(p_positive=rounded(Fraction(ok, den)), p_false=rounded(Fraction(bad, den)),
                first_k_95=first_ok_95, expected_checks=rounded(Fraction(paid, den)),
                expected_net=rounded(Fraction(4 * pos * den - q * paid, 4 * den)))


def powers(D, m, K, q, k):
    """Return cutoff, exact size and powers, with and without boundary randomization."""
    cutoff = critical(D, m, q, k)
    K0 = hard(D, m, q, k) - 1
    assert 0 <= K0 < K <= m
    null = dict(mass(m, K0, k))
    alt = dict(mass(m, K, k))
    den = comb(m, k)
    used = sum(n for x, n in null.items() if x >= cutoff)
    success = sum(n for x, n in alt.items() if x >= cutoff)
    coin = Fraction(den - 20 * used, 20 * null[cutoff - 1])
    assert 0 <= coin < 1
    return (cutoff, Fraction(used, den), Fraction(success, den), coin,
            (success + coin * alt.get(cutoff - 1, 0)) / den)


def fixed_plan(D, m, K, q):
    """Scan single-look sizes retrospectively. Never use the scan as a test."""
    assert D <= m
    best = [None, None]
    for k in range(m + 1):
        if 4 * (D - m + 2 * K) <= q * k:
            break
        cut, size, p, coin, r = powers(D, m, K, q, k)
        for i, prob in enumerate((p, r)):
            if best[i] is None or (best[i][0] < Fraction(19, 20) and prob > best[i][0]):
                best[i] = (prob, dict(k=k, min_x=cut, power=rounded(prob),
                                      achieves_95=20 * prob >= 19,
                                      size=rounded(Fraction(1, 20) if i else size),
                                      coin_on_x_one_less=rounded(coin) if i else 0,
                                      actual_net_at_k=(4*(D-m+2*K)-q*k)/4))
        if all(z[0] >= Fraction(19, 20) for z in best):
            break
    return {name: point[1] if point else None
            for name, point in zip(("threshold", "randomized"), best)}


def independent_order(tickets):
    """Deterministic label-blind clock for a descriptive, fixed-cost control only."""
    return sorted(tickets, key=lambda t:
                  hashlib.sha256(f"review/clock/1/{t.scope}/{t.i}".encode()).digest())


def example_path(D, tickets, q):
    """One charge per tick. This receives the key order fixed before opening a label."""
    m = len(tickets)
    x = 0
    for k in range(m + 1):
        if k:
            x += int(tickets[k - 1].delta == 1)
        if x >= hard(D, m, q, k):
            return dict(first=k, x=x, bound=(4*(D - m + 2*x) - q*k)/4)
    return dict(first=None, x=x, bound=(4*(D - m + 2*x) - q*m)/4)


def evaluate(D, hidden, q, inference=True):
    m = len(hidden)
    K = sum(t.delta == 1 for t in hidden)
    net = D - m + 2 * K
    den = comb(m, K)
    cuts = {k: hard(D, m, q, k) for k in range(m + 1)}
    best = next((k for k, c in cuts.items() if min(k, K) >= c), None)
    worst = next((k for k, c in cuts.items() if max(0, k - m + K) >= c), None)
    hist = histogram(m, K, cuts)
    assert (sum(hist) == den) == (worst is not None)
    assert next((k for k, n in enumerate(hist) if n), None) == best
    if worst is not None:
        assert max(k for k, n in enumerate(hist) if n) == worst
    result = dict(fee=q/4, all_assignments_guaranteed=D > m,
                  best_order=best, all_orders_at_K=worst, census_net=net-q*m/4,
                  fixed_order=example_path(D, independent_order(hidden), q),
                  random_hard=summarize(m, net, q, hist, den))
    assert result["random_hard"]["p_false"] == 0
    if inference:
        cap = min(64, m)
        opt, out = sequential(D, m, q, cap)
        hist = histogram(m, K, opt)
        stats = summarize(m, net, q, hist, den, cap)
        assert [rounded(v) for v in out[K]] == [stats[key] for key in (
            "p_positive", "p_false", "expected_checks")]
        worst_rate, worst_K = max((item[1], i) for i, item in enumerate(out))
        result["sequential"] = dict(stats, cap=cap, worst_K=worst_K,
            worst_error=rounded(worst_rate), thresholds={str(k): x for k, x in opt.items()})
        result["fixed_design"] = fixed_plan(D, m, K, q)
    return result


def sequential(D, m, q, cap):
    """Precompute a greedy always-monitored design without knowing K.

    A path stops on first success. At each time include as many of the largest
    surviving x values as possible, keeping the *cumulative* false claim
    probability <= 1/20 for every fixed K in [0,m].
    """
    assert 0 <= cap <= m
    den = [comb(m, K) for K in range(m + 1)]
    false = [0] * (m + 1)
    detected = [0] * (m + 1)
    paid = [0] * (m + 1)
    alive = [1]
    cuts = {}
    for k in range(cap + 1):
        left = m - k
        ways = [comb(left, j) for j in range(left + 1)]
        null = min(m, hard(D, m, q, k) - 1)
        for x in range(k, -1, -1):
            n = alive[x]
            if not n:
                continue
            if any(20 * (false[K] + n * ways[K-x]) > den[K]
                   for K in range(min(null, x + left), x - 1, -1)):
                break
            for K in range(x, x + left + 1):
                group = n * ways[K - x]
                if K <= null:
                    false[K] += group
                else:
                    detected[K] += group
                paid[K] += k * group
            cuts[k] = x
            alive[x] = 0
        alive = [a + b for a, b in zip([0] + alive, alive + [0])]
    rates = [Fraction(f, n) for f, n in zip(false, den)]
    assert max(rates) <= Fraction(1, 20)
    output = []
    for K in range(m + 1):
        censored = den[K] - detected[K] - false[K]
        assert censored >= 0
        output.append((Fraction(detected[K], den[K]), rates[K],
                       Fraction(paid[K] + cap*censored, den[K])))
    return cuts, output
