"""Integrate without replacement over all prefixes. Each event has an integer path count."""
from collections import Counter
from functools import lru_cache
from itertools import permutations
from math import factorial

from ..dominance.score import preferred
from ..reproduce import require

N = 8
COUNT = factorial(N)
KINDS = ("joint","single","replace","first")
FULL = (1<<N)-1


def decide(keys,law,method):
    # keys already rejected against zero are replaced by zero. Transitivity makes this lossless.
    @lru_cache(maxsize=None)
    def better(x,y):
        return x!=y and preferred(law[x],law[y])

    def update(i,mask,state):
        if method=="replace":
            return keys[mask|i]
        if method=="first":
            return state if mask else keys[i]
        candidate = keys[i] if method=="single" else keys[mask|i]
        return candidate if better(state,candidate) else state

    require(method in KINDS and len(keys)==FULL+1,"state space")
    return update


def advance(keys,law,method):
    step = decide(keys,law,method)
    states = {0:Counter({keys[0]:1})}
    curves,events = [Counter({keys[0]:COUNT})],[]
    for t in range(N):
        after,changes,counts = {},Counter(),Counter()
        scale = factorial(N-1-t)
        for mask,branch in states.items():
            require(sum(branch.values())==factorial(t),"prefix multiplicity")
            bits = FULL^mask
            while bits:
                bit = bits & -bits
                bits ^= bit
                dest = after.setdefault(mask|bit,Counter())
                for x,n in branch.items():
                    y = step(bit,mask,x)
                    dest[y] += n
                    counts[y] += n*scale
                    if y!=x:
                        changes[x,y] += n*scale
        require(sum(counts.values())==COUNT,"all paths")
        if method!="replace":
            require(all(preferred(law[x],law[y]) for x,y in changes),"state regression")
        curves.append(counts)
        events.append(changes)
        states = after
    return curves,events


def brute(keys,law,method):
    step = decide(keys,law,method)
    curves,events = [Counter() for _ in range(N+1)],[Counter() for _ in range(N)]
    curves[0][keys[0]] = COUNT
    for order in permutations(1<<i for i in range(N)):
        mask,x = 0,keys[0]
        for t,i in enumerate(order):
            y = step(i,mask,x)
            mask |= i
            curves[t+1][y] += 1
            if x!=y:
                events[t][x,y] += 1
            x = y
    return curves,events


def policies(base,changes,pmfs,explicit=False):
    if not changes:
        empty = [Counter({base:COUNT}) for _ in range(N+1)],[Counter() for _ in range(N)]
        return {k:empty for k in KINDS}
    keys = [changes.get(i,base) for i in range(FULL+1)]
    out = {k:advance(keys,pmfs,k) for k in KINDS}
    if explicit:
        for k,v in out.items():
            require(v==brute(keys,pmfs,k),"exhaustive "+k)
    require(out["replace"][0][-1]==Counter({keys[-1]:COUNT}),"full replacement")
    return out
