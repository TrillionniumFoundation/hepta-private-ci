"""Exact finite voting with deterministic tie breaks. No participant controls two votes."""
from math import comb

from prefix import require


def tolerance(count, i):
    """Largest number of arbitrary vote omissions keeping i, capped at population-1."""
    gap = min(count[i]-c-int(j < i) for j,c in enumerate(count) if j != i)
    return min(sum(count)-1, gap)


def decide(count, rule, k):
    v = count.index(max(count))
    return v if tolerance(count, v) >= k else rule


def certain(count, remaining, rule, k):
    """Settle as soon as every possible suffix leads to the same output."""
    viable = False
    for i in range(len(count)):
        if i == rule:
            continue
        gap = min(count[i]-c-int(j < i) for j,c in enumerate(count) if j != i)
        if gap-remaining >= k:
            return i
        if gap+remaining >= k:
            viable = True
    return None if viable else rule


def early(ballots, width, rule, k):
    n = len(ballots)
    require(type(k) is int and 0 <= k < n and 2 <= width <= 5 and 0 <= rule < width, "scope")
    count = [0]*width
    for j, v in enumerate(ballots, 1):
        require(0 <= v < width, "ballot")
        count[v] += 1
        result = certain(count, n-j, rule, k)
        if result is not None:
            return result, j
    raise ValueError("no result")


def subset_winners(count, n):
    """Count winning n-subsets, treating ballots as distinct even for the same label."""
    require(all(type(c) is int and c >= 0 for c in count)
            and 2 <= len(count) <= 5 and 1 <= n <= sum(count) <= 30, "subsets")
    ways = [0]*len(count)
    for i, available in enumerate(count):
        for chosen in range(1,min(available, n)+1):
            need = n-chosen
            coeff = [comb(available, chosen)]+[0]*need
            for j, m in enumerate(count):
                if j == i:
                    continue
                limit = min(m, chosen-int(j < i), need)
                nxt = [0]*(need+1)
                for v in range(limit+1):
                    scale = comb(m,v)
                    for p in range(need-v+1):
                        nxt[p+v] += coeff[p]*scale
                coeff = nxt
            ways[i] += coeff[need]
    require(sum(ways) == comb(sum(count), n), "partition")
    return ways
