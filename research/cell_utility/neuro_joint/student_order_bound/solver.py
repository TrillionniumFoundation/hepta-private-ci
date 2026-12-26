"""Exact batch schedules for uniformly hidden targets. No measures of network speed."""
from fractions import Fraction as F
from functools import cache
from heapq import heapify, heappop, heappush
from itertools import combinations

from ..amplitude.signals import check

RATIOS = tuple(map(F, (0, "1/3", "1/2", 1, 2, 3, 5)))
CHARGE = F(1, 50)


@cache
def schedules(n, b):
    if n == 0:
        return ((),)
    return tuple((k, *after) for k in range(1, min(b, n)+1) for after in schedules(n-k, b))


def means(plan):
    n = sum(plan)
    check(n > 0 and all(type(v) is int and v > 0 for v in plan))
    work = turns = 0
    left = n
    for k in plan:
        work += k*left
        turns += left
        left -= k
    check(2*work == n*n + sum(k*k for k in plan))
    check(turns == sum((i+1)*k for i, k in enumerate(plan)))
    return F(work, n), F(turns, n)


def cost(plan, ratio):
    reads, turns = means(plan)
    return reads + ratio*turns


def dynamic(n, b, ratio):
    check(type(n) is int and 1 <= b <= n and ratio >= 0 and type(ratio) is F)
    den, num = ratio.denominator, ratio.numerator
    prices, plans = [0], [()]
    for size in range(1, n+1):
        value, chosen = min((size*(k*den+num)+prices[size-k], k) for k in range(1, min(size, b)+1))
        prices.append(value)
        plans.append((chosen, *plans[size-chosen]))
    return plans[-1], F(prices[-1], n*den)


def marginal(n, b, ratio):
    check(type(n) is int and 1 <= b <= n and ratio >= 0 and type(ratio) is F)
    den, num = ratio.denominator, ratio.numerator
    # Double the objective and remove the plan-independent n^2 term.
    queue = [(den + 2*num*i, i) for i in range(1, n+1)]
    heapify(queue)
    bins = [0]*n
    value = den*n*n
    for _ in range(n):
        price, i = heappop(queue)
        value += price
        bins[i-1] += 1
        if bins[i-1] < b:
            heappush(queue, (price + 2*den, i))
    check(all(a >= b for a, b in zip(bins, bins[1:])))
    plan = tuple(k for k in bins if k)
    return plan, F(value, 2*n*den)


def optima(n, b, ratio):
    plans = {p: cost(p, ratio) for p in schedules(n, b)}
    best = min(plans.values())
    return [list(p) for p, v in plans.items() if v == best], best


def cut_points(n=4):
    lines = [means(p) for p in schedules(n, n)]
    points = {(a-c)/(d-b) for (a,b),(c,d) in combinations(lines,2) if b != d and (a-c)/(d-b) >= 0}
    return {str(k): optima(n, n, k)[0] for k in sorted(points) if len(optima(n, n, k)[0]) > 1}


def validate():
    pairs = brute = 0
    for n in range(1, 65):
        for b in range(1, n+1):
            for ratio in RATIOS:
                first, minimum = dynamic(n, b, ratio)
                second, lower = marginal(n, b, ratio)
                check(sum(first) == sum(second) == n and max(first) <= b and max(second) <= b)
                check(cost(first, ratio) == minimum == lower == cost(second, ratio))
                pairs += 1
                if n <= 10:
                    alternatives, target = optima(n, b, ratio)
                    check(list(first) in alternatives and list(second) in alternatives and minimum == target)
                    brute += 1
    rows = {}
    for r in RATIOS:
        plans, best = optima(4, 4, r)
        rows[str(r)] = dict(optima=plans, expected=str(CHARGE*best))
    return dict(pairs=pairs, exhaustive=brute, switches=cut_points(), prices=rows)
