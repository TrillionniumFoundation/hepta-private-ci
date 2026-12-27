"""Three synthetic ledger entries, with optional repetition of one report."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import permutations


class Entries:
    """Deduplicate only identical content under the same preassigned report tag."""
    def __init__(self):
        self.rows = {}

    def post(self,tag,payload):
        if not isinstance(payload,bytes) or not payload:
            raise ValueError("missing record")
        if tag in self.rows:
            if self.rows[tag]!=payload:
                raise ValueError("inconsistent report")
            return False
        self.rows[tag] = payload
        return True


def order(values,players):
    mask = 0
    outcome = [0]*3
    for k in players:
        updated = mask|(1<<k)
        outcome[k]+=values[updated]-values[mask]
        mask = updated
    return tuple(outcome)


@lru_cache(None)
def weights(c,i):
    # Position enumeration, independent of the formula. Only the first duplicate has a marginal.
    others = [j for j in range(3) if j!=i]
    counts = [[0]*8 for k in range(3)]
    for a,b in permutations(range(c+2),2):
        first = next(x for x in range(3) if x not in (a,b))
        seen = 0
        for _,agent in sorted(zip((a,b,first),[*others,i],strict=True)):
            now = seen|(1<<agent)
            counts[agent][now]+=1
            counts[agent][seen]-=1
            seen = now
    return counts,(c+1)*(c+2)


def position(values,c,i):
    coeffs,den = weights(c,i)
    return tuple(F(sum(x*y for x,y in zip(row,values,strict=True)),den) for row in coeffs)


def levels(values,i):
    others = [1<<j for j in range(3) if j!=i]
    j,k = others
    a = 1<<i
    return (values[a]-values[0],F(values[a+j]+values[a+k]-values[j]-values[k],2),
            values[7]-values[7-a])


def total(level,c):
    a,b,d = level
    return F(c*(c+1)*a+2*c*b+2*d,(c+1)*(c+2))


def increase(level,c):
    a,b,d = level
    return F(((2*a-b-d)*c+2*a+2*b-4*d)*(c-1),3*(c+1)*(c+2))


def no_growth(level):
    a,b,d = level
    return a<=d and 2*a<=b+d


def debit(level):
    # Least nonnegative bookkeeping debit per additional report for all c>=2.
    a,b,d = level
    slope = 2*a-b-d
    intercept = 2*a+2*b-4*d
    if slope<=0:
        return max(F(0),increase(level,2))
    from math import ceil
    point = max(2,ceil(1-2*intercept/slope))
    return max(F(0),increase(level,point)/(point-1))


def consolidated(keys,records,values):
    registry = Entries()
    for key in keys:
        registry.post(key,records[key])
    rows = [order(values,seq) for seq in permutations(registry.rows)]
    return tuple(F(sum(column),len(rows)) for column in zip(*rows,strict=True))
