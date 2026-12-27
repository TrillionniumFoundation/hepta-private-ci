"""Capacity-limited local choices on immutable, independently held development scores."""
from collections import Counter
from itertools import permutations,product
from pathlib import Path
import sys
import numpy as np

from massive_cell import PEERS
from massive_data import N,FRONT,ROOT
from massive_frontier import bank,deploy,groups,table
from massive_growth import problem
from massive_panel import body,digest,require

EMPTY = tuple(int(b) for b in PEERS)
USERS = tuple(range(4))


def edges(g):
    return sum(m.bit_count()-1 for m in g)


def valid(g):
    if len(g)!=4:
        return False
    sent = 0
    for keep,m in zip(EMPTY,g,strict=True):
        if type(m) is not int or not 0<m<16 or not keep&m or m.bit_count()>3:
            return False
        send = m^keep
        if sent&send:
            return False
        sent |= send
    return True


def feasible():
    opts = [[m for m in range(1,16) if m&keep and m.bit_count()<=3] for keep in EMPTY]
    return [g for g in product(*opts) if valid(g)]


def values(g,dev):
    return tuple(2*r[m]-m.bit_count()+1 for r,m in zip(dev,g,strict=True))


def response(g,i,dev):
    require(valid(g) and i in USERS,"proposal")
    used = 0
    for j in USERS:
        if j!=i:
            used |= g[j]^EMPTY[j]
    held = g[i]
    options = [m for m in dev[i] if m&EMPTY[i] and not (m^EMPTY[i])&used and m.bit_count()<=3]
    def gain(m):
        return 2*dev[i][m]-m.bit_count()+1
    choice = min(options,key=lambda m:(-gain(m),m))
    if gain(choice)<=gain(held):
        return g
    proposed = g[:i]+(choice,)+g[i+1:]
    require(valid(proposed) and sum(values(proposed,dev))>sum(values(g,dev)),"strict")
    return proposed


def paths(dev):
    seen = {}
    todo = [EMPTY]
    while todo:
        g = todo.pop()
        if g in seen:
            continue
        after = [response(g,i,dev) for i in USERS]
        seen[g] = [a for a in after if a!=g]
        todo.extend(seen[g])
    terminal = sorted(g for g in seen if not seen[g])
    return seen,terminal


def cycle(order,dev):
    require(tuple(sorted(order))==USERS,"order")
    g = EMPTY
    seq = [g]
    while True:
        changed = False
        for i in order:
            h = response(g,i,dev)
            if h!=g:
                changed = True
                seq.append(h)
                g = h
        if not changed:
            return seq


def pair(g,utility):
    base = utility[g]
    options = []
    for h,v in utility.items():
        if sum(a!=b for a,b in zip(g,h,strict=True))>2:
            continue
        delta = [a-b for a,b in zip(v,base,strict=True)]
        if min(delta)>=0 and sum(delta)>0:
            options.append((-sum(delta),h))
    return min(options)[1] if options else g


def extend(g,utility):
    seq = [g]
    while (h:=pair(g,utility))!=g:
        seq.append(h)
        g = h
    return seq


def policy(dev):
    allg = feasible()
    utility = {g:values(g,dev) for g in allg}
    best = max(map(sum,utility.values()))
    winners = [g for g in allg if sum(utility[g])==best]
    seen,terminal = paths(dev)
    traces = [(order,cycle(order,dev)) for order in permutations(USERS)]
    counts = Counter(seq[-1] for _,seq in traces)
    require(set(counts)<=set(terminal),"not stable")
    extra = {g:extend(g,utility) for g in terminal}
    selection = [dict(graph=g,frequency=counts[g],values=utility[g],exchange=extra[g],
                      extended=utility[extra[g][-1]]) for g in terminal]
    summary = dict(dev=dev,counts=dict(Counter(map(edges,allg))),base=utility[EMPTY],
                   maximum=best,best=winners,total=len(allg),reachable=len(seen),
                   transitions=sum(map(len,seen.values())),end=selection,cycles=traces,
                   dag=digest([[g,seen[g]] for g in sorted(seen)]))
    return summary,allg,counts,extra


def panel(data,pred,allg,counts,extra):
    # Deterministic routing. The same receiver id is used for all compared graphs.
    ids = np.repeat([i for i,j in data.description["selection"]],10)
    route = np.where(data.language<4,data.language,ids%4)
    masks = [(route==i)[:,None]&np.stack([data.language<4,data.language>=4],axis=1) for i in USERS]
    tab = [{m:np.sum((v==data.y)[:,None]&mask,axis=0).tolist() for m,v in pred.items() if m&b}
           for b,mask in zip(EMPTY,masks,strict=True)]
    def score(g):
        return np.asarray([r[m] for m,r in zip(g,tab,strict=True)],dtype=int)
    whole = {g:score(g) for g in allg}
    base = whole[EMPTY]
    averages = {}
    for k in sorted(set(map(edges,allg))):
        values = [v.sum(axis=0) for g,v in whole.items() if edges(g)==k]
        averages[k] = (np.sum(values,axis=0).tolist(),len(values))
    relevant = set(extra)|{seq[-1] for seq in extra.values()}
    results = []
    for g in sorted(relevant):
        out = deploy(data,pred,g)
        require(np.array_equal(out["peers"],whole[g]),"replay")
        removals = []
        for i,m in enumerate(g):
            for j,b in enumerate(EMPTY):
                if i==j or not m&b:
                    continue
                h = g[:i]+(m^b,)+g[i+1:]
                change = (whole[h]-whole[g]).sum(axis=0).tolist()
                require(change==out["withdraw_delta"][j],"single outgoing")
                removals.append([j,i,*change])
        results.append(dict(graph=g,vs_zero=(whole[g]-base).tolist(),removed=removals,**out))

    def average(mix):
        from fractions import Fraction
        require(sum(mix.values())==24,"cycles")
        wins = sum(n*whole[g] for g,n in mix.items())
        costs = sum(n*edges(g) for g,n in mix.items())
        bounds = []
        for j in (0,1):
            value = sum(n*Fraction(averages[edges(g)][0][j],averages[edges(g)][1])
                        for g,n in mix.items())
            delta = (int(wins[:,j].sum())-value)/24
            bounds.append([delta.numerator,delta.denominator])
        lowest = np.minimum.reduce([whole[g]-base for g in mix])
        gap = wins.sum(axis=0)-24*base.sum(axis=0)
        passed = gap[0]>=0 and gap[1]>0 and bounds[0][0]>=0 and bounds[1][0]>0
        return dict(edges=costs,totals=wins.tolist(),gap=gap.tolist(),per_order_random=bounds,
                    minimum=lowest.tolist(),nondamaging=bool(lowest.min()>=0),passed=bool(passed))
    negotiated = Counter()
    for g,n in counts.items():
        negotiated[extra[g][-1]] += n
    return dict(zero=base.tolist(),random=averages,table=tab,all=digest([[g,v.tolist()] for g,v in whole.items()]),
                cases=results,local=average(counts),pair=average(negotiated))


def study(blocks=None):
    task,demo,x,p,tests,_ = problem(blocks)
    models = bank(task,demo,x,p)
    v = next(iter(tests.values()))
    dev = groups(task,task.owner,v.x[N:FRONT],p,models)
    rule,allg,counts,extra = policy(table(task,dev))
    checks = {}
    for k,d in tests.items():
        choices = groups(task,task.owner,d.examples,p,models)
        checks[k] = panel(d,choices,allg,counts,extra)
    return dict(policy=rule,tests=checks)


if __name__=="__main__":
    if len(sys.argv)==1:
        result = study()
    else:
        require(sys.argv[1:]==["fourth"],"arguments")
        from massive_guard import fourth
        result = study(lambda t:dict(f=fourth(t)))
    sys.stdout.buffer.write(body(result)+b"\n")
