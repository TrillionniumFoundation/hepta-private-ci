"""Exact conditional F1 under a discrete measure. Units are D times the total mass."""
from collections import Counter
from math import lcm

D = lcm(*range(1,25))
Q = 1<<20
TREES = 96
MASS = Q*TREES


def check(ok,problem):
    if not ok:
        raise ValueError(problem)


def parts(mask):
    return tuple(i for i in range(12) if mask&(1<<i))


class Exact:
    def term(self,q,k,m):
        return (2*D//(k+m))*q

    def order(self,x,k):
        return 16*x+12-k


def solve(law,n,api):
    check(0<=n<=12 and sum(law.values())==MASS and all(0<=x<4096 and type(q) is int and q>0
                                                       for x,q in law.items()),"distribution")
    marginals = [Counter() for j in range(n)]
    visible = Counter()
    for truth,measure in law.items():
        size = truth.bit_count()
        visible[truth&((1<<n)-1)] += measure
        for j in parts(truth):
            if j<n:
                marginals[j][size] += measure
    empty = law.get(0,0)
    values = [D*empty]
    masks = [0]
    for k in range(1,n+1):
        scores = [sum(api.term(v,k,m) for m,v in row.items()) for row in marginals]
        best = sorted(range(n),key=lambda j:(-scores[j],j))[:k]
        masks.append(sum(1<<i for i in best))
        values.append(sum(scores[i] for i in best))
    check(max(values)<=D*MASS,"utility domain")
    optimum = max(range(n+1),key=lambda k:api.order(values[k],k))
    totals = [sum(row.values()) for row in marginals]
    peak = max(range(n),key=lambda j:totals[j]) if n else None
    reference = dict(
        joint=masks[optimum],
        majority=sum(1<<j for j,p in enumerate(totals) if p*2>MASS),
        mode=min(visible,key=lambda x:(-visible[x],x.bit_count(),parts(x))),
        nonempty=(1<<peak) if n and 2*empty<MASS else 0,
        single=(1<<peak) if n and totals[peak]>empty else 0,
    )
    return reference,masks,values


def direct(mask,law):
    k = mask.bit_count()
    exact = rounded = 0
    for y,count in law.items():
        d = k+y.bit_count()
        hit = (y&mask).bit_count()
        exact += count*(D if not d else (2*D*hit)//d)
        rounded += count*(10000 if not d else (20000*hit)//d)
    return exact,rounded


def exhaustive(law,n,report):
    outputs,masks,values = report
    picked = outputs["joint"]
    best = [None]*(n+1)
    rounded = -1
    candidate = None
    for act in range(1<<n):
        k = act.bit_count()
        score,value = direct(act,law)
        if act==picked:
            candidate = value
        rounded = max(rounded,value)
        rule = (-score,parts(act),act)
        if best[k] is None or rule<best[k]:
            best[k] = rule
    check([x[-1] for x in best]==masks and [-r[0] for r in best]==values,"optimal within every size")
    check(min((-v,i,masks[i]) for i,v in enumerate(values))[-1]==picked,"optimal cardinality")
    check(0<=rounded-candidate<MASS,"integer F1 rounding bound")
    return rounded-candidate
