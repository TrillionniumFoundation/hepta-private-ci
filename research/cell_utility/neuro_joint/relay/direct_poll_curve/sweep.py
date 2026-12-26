"""Exact delay sweep over on-demand polling, in integer microseconds."""
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import IDS,bit,check
from ..direct_lag_range.sweep import clocks,HOUR
from ..direct_tick_fold.codec import size


MODES = ("mass","upper","parallel")


def replay(tasks,times,prior,keyed,anchor,mode,low,maximum=HOUR):
    check(0<=low<=maximum and mode in MODES,"replay")
    high = maximum
    previous = [-1]*3
    pending = [[],[],[]]
    known = [0]*3
    wins = [0]*3
    history = {k:([0]*3,[0]*3) for k in tasks} if keyed else {}
    cap = 5
    top = [p.numerator for p in prior]
    scale = [p.denominator for p in prior]
    actions,frames = [],[]
    wire,queries,rounds,escapes = 33,0,0,0

    def update(i,j,raw):
        nonlocal high,wire
        arrivals = []
        keep = []
        for seq in pending[i]:
            _,key,trial,finish = times[seq]
            if raw or now-finish[i]>=low:
                if not raw:
                    high = min(high,now-finish[i])
                z = bit(tasks[key][i][trial])
                arrivals.append((seq,z))
                known[i] += 1
                wins[i] += z
                if keyed:
                    history[key][0][i] += 1
                    history[key][1][i] += z
            else:
                keep.append(seq)
        wire += 2+size(len(pending[i]),len(arrivals))
        pending[i] = keep
        frames.append((j,i,arrivals))

    for j,(now,key,trial,finish) in enumerate(times):
        if cap:
            asked = set()
            batch = False
            while True:
                best = pivot = None
                x,a,y,b = -1,1,-1,1
                highest = []
                for i in IDS:
                    n = known[i]+(history[key][0][i] if keyed else 0)
                    s = wins[i]+(history[key][1][i] if keyed else 0)
                    u = 0 if i in asked else len(pending[i])+(sum(times[seq][1]==key for seq in pending[i]) if keyed else 0)
                    lo = top[i]+scale[i]*s
                    hi = lo+scale[i]*u
                    denom = scale[i]*(1+n+u)
                    if lo*a>x*denom:
                        best,x,a = i,lo,denom
                    highest.append((hi,denom))
                    if u:
                        q = hi if mode=="upper" else scale[i]*u
                        if q*b>y*denom:
                            pivot,y,b = i,q,denom
                forced = all(i==best or x*d>v*a or x*d==v*a and best<i
                             for i,(v,d) in enumerate(highest))
                if forced and not (batch and pivot is not None):
                    chosen = best
                    break
                check(pivot is not None,"unresolved peer")
                rounds += int(not batch)
                batch = mode=="parallel"
                queries += 1
                escape = int(j-previous[pivot]>=70)
                wire += escape
                escapes += escape
                previous[pivot] = j
                update(pivot,j,False)
                asked.add(pivot)
            cap -= int(chosen!=anchor)
        else:
            chosen = anchor
        escape = int(j-previous[chosen]>=70)
        escapes += escape
        wire += 1+escape
        previous[chosen] = j
        if cap:
            pending[chosen].append(j)
        actions.append(chosen)
    late = sum(map(len,pending))
    tail = wire
    for i in IDS:
        if pending[i]:
            update(i,len(times),True)
    totals = (queries,wire,rounds,late,wire-tail,escapes)
    check(high>=low,"valid interval")
    return high,tuple(actions),frames,totals


def reference(tasks,times,prior,keyed,anchor,lag):
    # All received reports, no certificate optimization.
    used = 0
    actions = []
    totals = [0]*3
    wins = [0]*3
    current = {k:([0]*3,[0]*3) for k in tasks}
    pending = []
    for j,(now,key,trial,finish) in enumerate(times):
        if used==5:
            actions.append(anchor)
            continue
        remaining = []
        for seq in pending:
            _,k,t,end = times[seq]
            i = actions[seq]
            if end[i]+lag>now:
                remaining.append(seq)
                continue
            z = bit(tasks[k][i][t])
            totals[i] += 1
            wins[i] += z
            current[k][0][i] += 1
            current[k][1][i] += z
        pending = remaining
        score = [(prior[i]+wins[i]+(current[key][1][i] if keyed else 0))/
                 (1+totals[i]+(current[key][0][i] if keyed else 0)) for i in IDS]
        teacher = max(IDS,key=score.__getitem__)
        used += int(teacher!=anchor)
        actions.append(teacher)
        pending.append(j)
    return tuple(actions)


def partition(tasks,dates,prior,keyed,anchor,maximum=HOUR):
    times = clocks(dates)
    boundaries = {times[j][0]-e for seq,(_,_,_,ends) in enumerate(times)
                  for j in range(seq+1,len(times)) for e in ends if 0<=times[j][0]-e<maximum}
    low = 0
    pieces = []
    while low<=maximum:
        runs = [replay(tasks,times,prior,keyed,anchor,mode,low,maximum) for mode in MODES]
        high = min(z[0] for z in runs)
        check(high==maximum or high in boundaries,"critical witness")
        path = runs[0][1]
        check(all(z[1]==path for z in runs) and
              all(reference(tasks,times,prior,keyed,anchor,t)==path for t in {low,high}),"independent route")
        pieces.append((high,path,tuple(root(z[2]) for z in runs),tuple(z[3] for z in runs)))
        low = high+1
    check(len(pieces)<=len(boundaries)+1,"finite partition")
    summary = dict(candidate_boundaries=len(boundaries),candidate_root=root(sorted(boundaries)),
                   pieces=len(pieces),traces=root(pieces),distinct_paths=len({z[1] for z in pieces}))
    return pieces,summary
