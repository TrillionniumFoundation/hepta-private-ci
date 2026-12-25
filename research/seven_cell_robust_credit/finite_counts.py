"""Exact binary likelihood paths, and integer enclosures for finite.py."""
from collections import Counter
from fractions import Fraction
from itertools import combinations
import json
from math import comb, lcm

from finite import require, stop


def choose(n, k):
    return comb(n, k) if 0 <= k <= n else 0


def count(n, level):
    # The largest null is K=floor(n/2). Couple smaller K by removing
    # positives at random. Crossing is increasing under every such change
    # in the other direction, for both the adaptive rule and the LR mixture.
    k = n//2
    alternatives = [k+(j*(n-k)+3)//4 for j in (1,2,3,4)]
    norm = comb(n, k)
    unit = lcm(*(comb(n,a) for a in alternatives))
    weights = [norm*unit//comb(n,a) for a in alternatives]
    dp = Counter({0: 1})
    crossed = 0
    for t in range(1,n+1):
        nxt = Counter()
        for w in range(max(0,t-(n-k)), min(t,k)+1):
            paths = dp[w]+dp[w-1]
            if not paths or t-w == n-k:
                continue
            ways = comb(n-t,k-w)
            lr = sum(weight*choose(n-t,a-w) for a,weight in zip(alternatives, weights, strict=True))
            if lr >= 4*level*unit*ways:
                crossed += paths*ways
            else:
                nxt[w] = paths
        dp = nxt
    require(crossed*level<=norm, "likelihood size")
    return crossed


def envelope(n, level, upper):
    # All paths to w wins, l losses share the denominator
    # 4^(w+l) times product_{i<w}(n-2i). For each live state keep
    # component-wise extrema. Optimistic stopping contains the true crossing
    # event. Pessimistic stopping is contained in it, including earlier hits.
    k = n//2
    dp = {0: (1, [1]*4, 1)}
    extremum = max if upper else min
    crossed = 0
    for t in range(1,n+1):
        nxt = {}
        for w in range(max(0,t-(n-k)), min(t,k)+1):
            losses = t-w
            if losses >= n-k:
                continue
            incoming = []
            for win in (0, 1):
                a = w-win
                if a not in dp:
                    continue
                paths, caps, base = dp[a]
                r = n-2*a
                q = n-2*(t-1-a)
                if win:
                    v = [c*(4*r+j*q) for j,c in enumerate(caps,1)]
                    den = 4*r*base
                elif r == 0:
                    v, den = [4*c for c in caps], 4*base
                else:
                    v, den = [c*(4-j) for j,c in enumerate(caps,1)], 4*base
                incoming.append((paths,v,den))
            if not incoming:
                continue
            paths = sum(row[0] for row in incoming)
            v = [extremum(row[1][i] for row in incoming) for i in range(4)]
            den = incoming[0][2]
            require(all(row[2]==den for row in incoming), "denominator")
            if sum(v) >= 4*level*den:
                crossed += paths*comb(n-t,k-w)
            else:
                nxt[w] = paths, v, den
        dp = nxt
    return crossed


def enumerate_binary(n, level):
    successes = 0
    for positive in combinations(range(n), n//2):
        row = [-17]*n
        for i in positive:
            row[i] = 17
        successes += int(stop(row, level)>0)
    return successes


def main():
    table, worst = [], {}
    for level in (2,20):
        for n in range(1,129):
            paths = comb(n,n//2)
            lr = count(n, level)
            lo = envelope(n, level, False)
            hi = min(envelope(n, level, True), paths//level)
            require(0<=lo<=hi<=paths//level, "interval")
            if n<=16:
                exact = enumerate_binary(n, level)
                require(lo<=exact<=hi, "exact inside")
                lo = hi = exact
            table.append([level,n,paths,lr,lo,hi])
        subset = [r for r in table if r[0]==level]
        worst[level] = {field:[str(value),size] for field, j in
                        (("likelihood",3), ("finite_lower",4), ("finite_upper",5))
                        for value,size in [max((Fraction(r[j],r[2]),r[1]) for r in subset)]}
        worst[level]["unresolved"] = sum(r[4]<r[5] for r in subset)
    return dict(worst=worst, schema=["threshold","N","null_paths","likelihood","finite_lo","finite_hi"], counts=table)


if __name__ == "__main__":
    print(json.dumps(main(),sort_keys=True))
