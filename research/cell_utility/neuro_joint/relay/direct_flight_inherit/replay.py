"""Repeat the same hidden outcomes, with no additional independence credit."""
from functools import lru_cache
from fractions import Fraction as F
from itertools import product
from .history import initial,update,buy


@lru_cache(None)
def repeated(y,method,persistent):
    # 0 gate closed, 1 opened with failure, 2 opened with success.
    # With a closed gate there is no conditional attempt.
    k = len(y)
    moments = {i:[F(0)]*3 for i in (1,2,4,8)}
    domain = (0,2) if persistent else (0,1,2)
    for sample in product(domain,repeat=k):
        w = F(1,2**k) if persistent else F(2**sample.count(0),4**k)
        state = initial(method)
        gain = purchases = 0
        seen = set()
        for copies in range(1,9):
            if buy(method,state):
                for i,flag in enumerate(sample):
                    if not flag or not buy(method,state):
                        continue
                    z = flag-1
                    state = update(method,state,z)
                    gain += z*y[i]-11
                    purchases += 1
                    seen.add(i)
            if copies in moments:
                line = moments[copies]
                for j,x in enumerate((gain,purchases,len(seen))):
                    line[j] += w*x
    return moments
