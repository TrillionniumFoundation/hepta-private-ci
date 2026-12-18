"""Exact, finite conditional growth/quality trade-off, with no measured law."""
from fractions import Fraction as F
from itertools import product
from math import comb
from bisect import bisect_right
from itertools import accumulate
from coupling import P, Q, STEP


def robust(n, a, b, den, fail):
    """Integer Bellman numerator under every adapted binary coupling.

    X adverse, Y delivery. Probability of X is a/den, Y is b/den. The
    failure terminal is increasing in X, decreasing in Y. Previous
    history may select any coupling.
    """
    assert 0 < a < b < den
    lo = max(a+b-den, 0)
    val = [[int(fail(i, j)) for j in range(n+1)] for i in range(n+1)]
    counts = [0,0,0]   # lower t best, higher t best, equal
    for s in range(n, 0, -1):
        prev = []
        for i in range(s):
            row = []
            for j in range(s):
                u, v = val[i][j], val[i+1][j]
                w, z = val[i][j+1], val[i+1][j+1]
                assert v >= u >= w and v >= z >= w
                delta = z-v-w+u
                counts[0 if delta < 0 else 1 if delta > 0 else 2] += 1
                row.append((den-a-b)*u+a*v+b*w+(a if delta>=0 else lo)*delta)
            prev.append(row)
        val = prev
    return val[0][0], counts


def nested(n, a, b, den):
    """Distribution numerator for i<=j under maximally positive coupling."""
    return {(i, j): comb(n, j)*comb(j, i)*a**i*(b-a)**(j-i)*(den-b)**(n-j)
            for j in range(n+1) for i in range(j+1)}


def check_rectangles():
    cases = 0
    for n, (a,b) in product(range(1,7), [(1,2), (1,4), (2,4), (3,4)]):
        mass = nested(n, a,b,5)
        for k, m in product(range(n+1), range(n+1)):
            def fail(i,j):
                return i > k or j < m
            ans, counts = robust(n, a,b,5,fail)
            assert counts[0] == 0
            assert ans == sum(v for ij,v in mass.items() if fail(*ij))
            cases += 1
    return cases


def tradeoff(n, min_y, deficit, inventory):
    # The thresholds are selected from a hypothetical law before seeing data.
    h, den = STEP, 20
    a,b = int(P*den), int(Q*den)
    assert F(a,den)==P and F(b,den)==Q and min_y*h > deficit
    scale = den**n
    cap = scale//20
    mass = nested(n,a,b,den)
    assert sum(mass.values()) == scale
    rect = []
    for m in range(min_y,n+1):
        tail = sum(w for (i,j), w in mass.items() if j < m)
        if tail > cap:
            break
        for k in range(n+1):
            risk = sum(w for (i,j), w in mass.items() if i > k or j < m)
            if risk <= cap:
                rect.append((F(h*k+inventory, h*m-deficit), m, k, risk))
                break
    R, m, k, risk = min(rect)
    assert robust(n,a,b,den,lambda i,j: i>k or j<m)[0] == risk

    rates = sorted({F(h*i+inventory, h*j-deficit)
                   for i in range(n+1) for j in range(min_y,n+1)})
    def estimate(r):
        return robust(n, a,b,den, lambda i,j: (
            j<min_y or (h*i+inventory)*r.denominator > (h*j-deficit)*r.numerator))
    left, right = -1, len(rates)-1
    while left+1 < right:
        mid = (left+right)//2
        if estimate(rates[mid])[0] <= cap:
            right = mid
        else:
            left = mid
    optimum = rates[right]
    value, counts = estimate(optimum)
    assert left >= 0 and value <= cap < estimate(rates[left])[0]
    # The rectangle is feasible for the ratio surrogate at min_y.
    assert optimum <= R
    return dict(n=n, min_progress_units=min_y, deficit=deficit, inventory=inventory,
                failure_budget="1/20", growth_credit=min_y*h-deficit,
                rectangle=dict(honest_share=str(max(0,1-R)), min_y=m, max_x=k,
                               risk=str(F(risk,scale))),
                direct=dict(honest_share=str(max(0,1-optimum)), risk=str(F(value,scale)),
                            next_stricter_ratio=str(rates[left]),
                            next_stricter_risk=str(F(estimate(rates[left])[0],scale)),
                            low_high_tie_nodes=counts))


def count_bound(weights, cap):
    assert cap >= 0 and all(w>0 for w in weights)
    return len(weights)-bisect_right(list(accumulate(sorted(weights))), cap)


def count_check():
    cases = 0
    for weights in product((2,7,31), repeat=5):
        masks = [(sum(w*m for w,m in zip(weights, mask)), sum(mask))
                 for mask in product((0,1), repeat=5)]
        for cap in range(sum(weights)+1):
            assert count_bound(weights, cap) == 5-max(m for w,m in masks if w<=cap)
            cases += 1
    weights = [v for v in (2,7,31,123) for _ in range(16)]
    cap = 300
    return dict(exhaustive_cases=cases, weights_per_16=weights[::16],
                total=sum(weights), max_nonhonest=cap,
                min_honest_count=count_bound(weights,cap),
                min_honest_by_min_weight=max(0,len(weights)-cap//min(weights)),
                min_honest_by_max_weight=-(-(sum(weights)-cap)//max(weights)),
                segment_blocks=len(weights))


def study():
    return dict(rectangle_checks=check_rectangles(),
                scenarios=[tradeoff(32,12,0,0),tradeoff(64,30,4,3)],
                count=count_check())
