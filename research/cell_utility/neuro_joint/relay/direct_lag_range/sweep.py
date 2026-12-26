"""Exact dispatch traces for every real delay, on a microsecond clock."""
from fractions import Fraction as F
from heapq import heappush,heappop
from prefix import root
from ..direct_repeated.study import bit,check,IDS
from ..direct_queue.replay import usec


HOUR = 3600*1000000


def clocks(dates):
    first = dates[0][0]
    return [(usec(r-first),k,t,[usec(e-first) for e in end]) for r,k,t,_,end in dates]


def replay(tasks,times,prior,keyed,low,maximum=HOUR):
    check(0<=low<=maximum,"range")
    # (numerator + denominator * successes)/(denominator * (mass + observations))
    mass = 2 if prior is None else 1
    initial = [F(1)]*3 if prior is None else prior
    top = [p.numerator for p in initial]
    scale = [p.denominator for p in initial]
    n,s = [0]*3,[0]*3
    local = {k:([0]*3,[0]*3) for k in tasks} if keyed else {}
    heap,actions,returns = [],[],[]
    high = maximum
    for j,(now,k,t,ends) in enumerate(times):
        while heap and heap[0][0]+low<=now:
            finish,seq,owner,trial,i = heappop(heap)
            z = bit(tasks[owner][i][trial])
            n[i] += 1
            s[i] += z
            if keyed:
                local[owner][0][i] += 1
                local[owner][1][i] += z
            high = min(high,now-finish)
            returns.append((j,seq,z))
        # Compare by exact cross products, keeping the first on equality.
        a,b,idx = -1,1,None
        for i in IDS:
            y = s[i] + (local[k][1][i] if keyed else 0)
            m = n[i] + (local[k][0][i] if keyed else 0)
            u,v = top[i]+scale[i]*y,scale[i]*(mass+m)
            if u*b>a*v:
                a,b,idx = u,v,i
        actions.append(idx)
        heappush(heap,(ends[idx],j,k,t,idx))
    check(high>=low and len(returns)+len(heap)==len(actions),"interval")
    return high,tuple(actions),tuple(returns)


def partition(tasks,dates,prior,keyed,maximum=HOUR):
    times = clocks(dates)
    # Independent, policy-agnostic finite upper bound on interval count.
    points = {times[j][0]-end for i,(_,_,_,ends) in enumerate(times)
              for j in range(i+1,len(times)) for end in ends if 0<=times[j][0]-end<maximum}
    pieces = []
    low = 0
    while low<=maximum:
        high,actions,receipts = replay(tasks,times,prior,keyed,low,maximum)
        check(high==maximum or high in points,"event witness")
        pieces.append((high,actions,receipts))
        low = high+1
    check(len(pieces)<=len(points)+1,"finite coverage")
    return pieces,points


def compact(pieces,points):
    last = None
    path_changes = 0
    first_change_after = None
    previous = -1
    for high,path,receipts in pieces:
        check(previous<high,"increasing endpoints")
        if last is not None and path!=last:
            path_changes += 1
            if first_change_after is None:
                first_change_after = previous
        previous = high
        last = path
    return dict(candidate_boundaries=len(points),candidate_root=root(sorted(points)),
                intervals=len(pieces),segments=path_changes+1,
                distinct=len({p for _,p,_ in pieces}),first_change_after=first_change_after,
                endpoint_root=root([x[0] for x in pieces]),traces=root(pieces))
