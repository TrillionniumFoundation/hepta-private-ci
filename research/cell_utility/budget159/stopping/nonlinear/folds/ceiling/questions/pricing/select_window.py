"""Delay one paid question, choose its window and margin by a development sweep."""
from collections import defaultdict
from fractions import Fraction as F

COSTS = (0,1,2,4,8)  # sixty-fourths
FIXED = ("none","first","second","gap","position")
SEARCH = ("window","robust")
NONE = (0,0,-1)


def pack(task,trial):
    errors = [j for j,(_,y,p,_) in enumerate(trial,1) if y!=p]
    return int(task),errors[0] if len(errors)==1 else 0,tuple(r[3] for r in trial)


def bill(example,policy,limit=16):
    task,target,gaps = example
    start,end,threshold = policy
    for j,gap in enumerate(gaps,1):
        if start<=j and (end==limit+1 or j<=end) and (threshold is None or gap<=threshold):
            return int(j==target),1
    return 0,0


def meter(rows,policy,cost,limit=16):
    by_task = defaultdict(int)
    gain = paid = 0
    for row in rows:
        a,b = bill(row,policy,limit)
        gain += a
        paid += b
        by_task[row[0]] += a*64-cost*b
    total = 64*gain-cost*paid
    return gain,paid,total,total-max(by_task.values())


def rank(policy,m,robust):
    a,b,z = policy
    gain,paid,net,worst = m
    return (worst if robust else net,net,-paid,-a,-b,-z if z is not None else 0)


def fixed(rows,cost,limit=16):
    choices = [NONE]+[(j,j,None) for j in range(1,limit+1)]
    return max(choices,key=lambda p:rank(p,meter(rows,p,cost,limit),False))


def events(rows,start,end,limit):
    points = defaultdict(list)
    for g,target,gaps in rows:
        best = None
        states = []
        stop = len(gaps) if end==limit+1 else min(end,len(gaps))
        for j in range(start,stop+1):
            z = gaps[j-1]
            if best is None or z<best:
                best = z
                states.append((z,j))
        gain = fee = 0
        for z,j in reversed(states):
            saved = int(j==target)
            if saved!=gain or not fee:
                points[z].append((g,saved-gain,1-fee))
            gain,fee = saved,1
    return points


def select(rows,limit=16):
    tasks = {g for g,_,_ in rows}
    best = {(c,b): (rank(NONE,(0,0,0,0),b),NONE) for c in COSTS for b in (False,True)}
    for start in range(1,limit+1):
        for end in range(start,limit+2):
            points = events(rows,start,end,limit)
            gains = dict.fromkeys(tasks,0)
            paid = dict.fromkeys(tasks,0)
            a = n = 0
            for gap in sorted(points):
                for g,da,dn in points[gap]:
                    gains[g] += da
                    paid[g] += dn
                    a += da
                    n += dn
                pol = (start,end,gap)
                for c in COSTS:
                    total = a*64-c*n
                    worst = total-max(gains[g]*64-c*paid[g] for g in tasks)
                    for robust in (False,True):
                        key = rank(pol,(a,n,total,worst),robust)
                        if key>best[c,robust][0]:
                            best[c,robust] = key,pol
    result = {}
    for c in COSTS:
        result[c] = {"position":fixed(rows,c,limit)}
        for b,name in enumerate(SEARCH):
            key,p = best[c,bool(b)]
            if rank(p,meter(rows,p,c,limit),b)!=key:
                raise ValueError("development mismatch")
            result[c][name] = p
    return result


def region(candidate,controls):
    """Strictly better than every fixed rule, intersected with nonnegative prices."""
    a,n = candidate
    low = high = None
    for b,m in controls:
        if n==m:
            if a<=b:
                return None
            continue
        bound = F(a-b,n-m)
        if n<m:
            low = bound if low is None else max(low,bound)
        else:
            high = bound if high is None else min(high,bound)
    if high is not None and high<=max(low or F(),F()):
        return None
    return dict(lower=str(max(low or F(),F())),include_zero=low is None or low<0,
                upper=None if high is None else str(high))
