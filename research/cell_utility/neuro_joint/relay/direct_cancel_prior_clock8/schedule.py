"""Exact optimization of pre-agreed synchronization times, before any label."""
from collections import Counter
from functools import lru_cache
from fractions import Fraction as F
from math import lcm
from ..direct_repeated.study import check
from ..direct_cancel_quota8.service import CELLS,PRIMARY


A = 8
PRIORS = {"primary":((7,0,1),(4,4,0)), "neutral":((4,0,4),(4,4,0)),
          "informed":((7,0,1),(6,2,0))}
SCALE = lcm(100000,2*64*9*lcm(*range(1,A+PRIMARY*8+1))**3)
TOLL = 644*(SCALE//100000)
VIEWS = ("paid","all")
MIX = (0,1,2)
POLICIES = ("local","full","changed")+tuple(f"{v}{a}" for v in VIEWS for a in MIX)
MAIN = "primary/paid1"


def ratio(x):
    return [x.numerator,x.denominator]


def amount(n):
    return ratio(F(n,SCALE))


@lru_cache(None)
def benefit(success,local,m,q):
    check(0<success<A and 0<=local<=PRIMARY and 0<=m<=7*PRIMARY,"slots")
    check(m<=q<=m*PRIMARY,"remote squares")
    v = F(2*success*(A-success),A*A)
    shared = v*A*m/((A+1)*(A+local)*(A+local+m))
    harm = v*(F(local*m*m,A+local)+A*m+q)/((A+1)*(A+local+m)**2)
    check((shared*SCALE).denominator==(harm*SCALE).denominator==1,"integer scale")
    return int(shared*SCALE),int(harm*SCALE)


def slots(periods):
    # A bucket starts after its boundary. The last bucket can be empty.
    length = max(map(len,periods))
    blocks = [Counter() for _ in range(length//8+1)]
    counts = [[0]*8 for _ in range(2)]
    def freeze():
        return tuple(tuple(row) for row in counts)
    snapshots = [freeze()]
    for i in range(length):
        for c in CELLS:
            if i>=len(periods[c]):
                continue
            p = periods[c][i]-1
            check(p in (0,1,2),"period")
            if p==2:
                continue
            before = counts[p][c]
            blocks[i//8][p,c,before] += 1
            counts[p][c] += int(before<PRIMARY)
        if (i+1)%8==0:
            snapshots.append(freeze())
    check(len(blocks)==len(snapshots),"blocks")
    return blocks,snapshots


def edges(blocks,snapshots,prior):
    # Start s fixes the latest delivered prefix up to the next boundary.
    values = {}
    for s,counts in enumerate(snapshots):
        exposed = []
        for row in counts:
            a,b = sum(row),sum(x*x for x in row)
            exposed.append([(a-v,b-v*v) for v in row])
        gain,loss,bill,risk = 0,0,0,0
        for end in range(s+1,len(blocks)+1):
            for (p,c,L),times in blocks[end-1].items():
                m,q = exposed[p][c]
                u,v = benefit(prior[p][0],L,m,q)
                gain += u*times
                loss += v*times
                if L<PRIMARY:
                    bill += u*times
                    risk += v*times
            values[s,end] = (bill,risk,gain,loss)
    return values


def evaluate(segments,n,plan):
    check(tuple(sorted(set(plan)))==plan and all(0<k<n for k in plan),"sequence")
    cuts = (0,)+plan+(n,)
    pairs = [segments[a,b] for a,b in zip(cuts,cuts[1:])]
    return tuple(map(sum,zip(*pairs,strict=True)))


def value(v,weighted,view):
    pos = 2*VIEWS.index(view)
    return weighted*v[pos]-(2-weighted)*v[pos+1]


def solve(segments,n,weighted,view):
    # Integer values are doubled. The sink needs no message.
    best = {0:(0,0,())}
    for j in range(1,n+1):
        add = int(j<n)
        choices = []
        for i in range(j):
            prev,size,used = best[i]
            cost = prev+2*TOLL*add-value(segments[i,j],weighted,view)
            choices.append((cost,size+add,used+((j,) if add else ())))
        best[j] = min(choices)
    cost,size,used = best[n]
    check(cost==2*TOLL*size-value(evaluate(segments,n,used),weighted,view),"score")
    return used


def portfolio(periods):
    blocks,snapshots = slots(periods)
    n = len(blocks)
    full = tuple(range(1,n))
    changed = tuple(i for i in full if snapshots[i]!=snapshots[i-1])
    policies = {}
    for name,prior in PRIORS.items():
        intervals = edges(blocks,snapshots,prior)
        plans = dict(local=(),full=full,changed=changed)
        for view in VIEWS:
            for weighted in MIX:
                plans[f"{view}{weighted}"] = solve(intervals,n,weighted,view)
        check(tuple(plans)==POLICIES,"alternatives")
        check(evaluate(intervals,n,changed)==evaluate(intervals,n,full),"idle savings")
        for policy,indices in plans.items():
            v = evaluate(intervals,n,indices)
            estimates = {}
            for j,view in enumerate(VIEWS):
                gain,harm = v[2*j:2*j+2]
                root = F(harm+len(indices)*TOLL,gain+harm) if gain+harm else None
                estimates[view] = dict(shared=amount(gain),harm=amount(harm),
                                       threshold=None if root is None else ratio(root))
            policies[name+"/"+policy] = dict(boundaries=list(indices),effects=estimates)
    return policies
