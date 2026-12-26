"""Reachable prefix unions under independent constant offsets."""
from fractions import Fraction as F
from itertools import product
from ..direct_repeated.study import check,IDS
from ..direct_queue.replay import usec


def times(dates):
    origin = dates[0][0]
    return {(key,t):tuple(usec(at-origin) for at in start)
            for _,key,t,start,end in dates}


def observed(starts,offsets,count):
    order = sorted((min(v+d for v,d in zip(times,offsets,strict=True)),key)
                   for key,times in starts.items())
    return tuple(sorted(k for _,k in order[:count]))


def permitted(order,r,pivot):
    if any(k==pivot for _,k in order[:r]):
        s,k = order[r-1]
        return (s,True,s,True) if k==pivot else None
    lo,include_lo = (None,False) if r==0 else (order[r-1][0],order[r-1][1]<pivot)
    hi,k = order[r]
    include_hi = k>pivot
    if lo==hi and not (include_lo and include_hi):
        return None
    return lo,include_lo,hi,include_hi


def point(region,left,right):
    lo,clo,hi,chi = region
    a = left if lo is None else max(left,lo)
    b = min(right,hi)
    if a>b or (a==b and ((a==lo and not clo) or (b==hi and not chi))):
        return None
    return (F(a)+F(b))/2


def realize(box):
    a = max(lo for lo,_,_,_ in box if lo is not None)
    b = min(hi for _,_,hi,_ in box)
    check(a>=b,"fixed pivot")
    for extra in (F(0),F(1,4)):
        values = [point(interval,b-extra,a+extra) for interval in box]
        if None not in values:
            center = (min(values)+max(values))/2
            offsets = tuple(center-x for x in values)
            check(max(offsets)-min(offsets)<=a-b+2*extra,"witness")
            return a-b,extra!=0,offsets
    raise ValueError("unreachable box")


def reachable(starts,count):
    check(0<count<len(starts) and all(len(r)==3 for r in starts.values()),"sizes")
    orders = [sorted((row[i],k) for k,row in starts.items()) for i in IDS]
    sets = {}
    feasible = 0
    for lengths in product(range(count+1),repeat=3):
        keys = tuple(sorted({k for i,r in enumerate(lengths) for _,k in orders[i][:r]}))
        if len(keys)!=count:
            continue
        for pivot in keys:
            box = [permitted(orders[i],r,pivot) for i,r in enumerate(lengths)]
            if None in box:
                continue
            width,strict,offsets = realize(box)
            check(observed(starts,offsets,count)==keys,"direct witness")
            feasible += 1
            record = width,strict,offsets,pivot,lengths
            if keys not in sets or record<sets[keys]:
                sets[keys] = record
    check(feasible>0 and admitted(sets,0)==[observed(starts,(0,0,0),count)],"zero")
    return sets,feasible


def admitted(sets,bound):
    return sorted(k for k,(d,strict,*_) in sets.items()
                  if bound is None or d<2*bound or d==2*bound and not strict)
