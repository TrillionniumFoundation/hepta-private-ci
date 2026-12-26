"""Unconditional successful-prefix expectation before an independent abort."""
from fractions import Fraction as F
from functools import lru_cache
from math import comb,lcm
from ..direct_flight.simulator import check
from ..direct_flight_uniform.solve import patterns
from ..direct_flight_uniform.tree import setup,symbols
from ..direct_flight_obscured.tree import alternatives

GRID = (F(0),F(1,1000),F(1,100),F(1,20))
RESOLUTION = 1<<32


def choose(n,k):
    return comb(n,k) if 0<=k<=n else 0


@lru_cache(None)
def locate(n,p):
    # rows indexed by law then one-based deployment t.
    # entries identify trigger position, induced law and subset count.
    keys = {r:i for i,r in enumerate(alternatives(p))}
    matrix = []
    for law in alternatives(n):
        start = law[0]
        cut = law.count(start)
        schedule = []
        for t in range(1,n+1):
            slots = []
            for i in range(p):
                for j in range(p+1):
                    if t<=cut:
                        mult = choose(t-1,i)*choose(cut-t,j-i-1)*choose(n-cut,p-j)
                    else:
                        mult = choose(cut,j)*choose(t-cut-1,i-j)*choose(n-t,p-i-1)
                    if mult:
                        reduced = (start,)*j+(not start,)*(p-j)
                        slots.append((i,keys[reduced],mult))
            check(sum(m for _,_,m in slots)==choose(n-1,p-1),"slot mass")
            schedule.append(slots)
        matrix.append(schedule)
    return matrix


@lru_cache(None)
def income(profile,paid,code):
    n,m,k,total = profile
    p,unit = setup(profile,paid)
    amount = [[0]*len(alternatives(p)) for _ in range(p)]
    for path,weights in patterns(p,k):
        index = 0
        for i,status in enumerate(path):
            if not status:
                if paid:
                    index = 4*index+4
                continue
            buy = code>>index&1
            if buy:
                net = total*int(status==2)-11*k
                for j,w in enumerate(weights):
                    amount[i][j] += net*w
            index = index*symbols(paid)+1+buy*status
    return amount


def expected(target,paid,codes,weights):
    n,m,k,total,gross = target
    profile = target[:4]
    p,unit = setup(profile,paid)
    denominator = lcm(*(z.denominator for z in weights))
    purchases = [[0]*len(alternatives(p)) for _ in range(p)]
    for code,z in zip(codes,weights,strict=True):
        item = income(profile,paid,code)
        w = int(z*denominator)
        for a,x in zip(purchases,item,strict=True):
            for h,count in enumerate(x):
                a[h] += w*count
    base = F(gross-22*m,2*n)
    prefix = []
    for schedule in locate(n,p):
        money = [F(0)]
        for slot in schedule:
            good = sum(mult*purchases[i][law] for i,law,mult in slot)
            money.append(money[-1]+base+F(good,denominator*comb(n,p)*unit))
        prefix.append(tuple(money))
    return prefix


def value(row,sunk,u):
    # With probability u the opening before the next deployment fails.
    check(0<=u<=1,"rate")
    amount = row[-1]
    for v in reversed(row[:-1]):
        amount = (1-u)*amount+u*(v-sunk)
    return amount


def cutoff(row,sunk):
    # Discounting by survival through the whole batch leaves a strictly
    # decreasing expression, since each failed prefix is strictly negative.
    check(max(row[:-1])<sunk,"negative failed prefixes")
    if row[-1]<=0:
        return 0,0
    scale = lcm(*(v.denominator for v in row))
    terms = [int((x-sunk)*scale) for x in row[:-1]]
    terminal = int(row[-1]*scale)
    def positive(numer):
        z = terminal
        level = 1
        for loss in reversed(terms):
            z = z*(RESOLUTION-numer)+loss*numer*level
            level *= RESOLUTION
        return z>0
    lo,hi = 0,RESOLUTION
    while hi-lo>1:
        mid = (lo+hi)//2
        if positive(mid):
            lo = mid
        else:
            hi = mid
    a,b = F(lo,RESOLUTION),F(hi,RESOLUTION)
    check(value(row,sunk,a)>0>=value(row,sunk,b),"threshold bracket")
    return a,b


def risk(prefix,sunk):
    terminal = min(row[-1] for row in prefix)
    brackets = [cutoff(row,sunk) for row in prefix]
    lo,hi = min(brackets)
    shared = terminal/(terminal+sunk) if terminal>0 else 0
    return dict(minimum=terminal,maximum=max(row[-1] for row in prefix),
                shared=shared,independent=[lo,hi],binding=brackets.index((lo,hi)),
                grid={str(u):min(value(row,sunk,u) for row in prefix) for u in GRID},
                # A mismatch after sending a complete reply also sinks that reply.
                least_prefix=min(min(row) for row in prefix),
                highest_failed=max(max(row[:-1]) for row in prefix))
