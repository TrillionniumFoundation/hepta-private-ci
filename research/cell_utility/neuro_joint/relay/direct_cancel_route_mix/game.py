"""Small exact matrix game with a separable best-response certificate."""
from fractions import Fraction as F
from math import lcm
from ..direct_repeated.study import check


def numbers(values):
    den = lcm(*(v.denominator for v in values))
    nums = [v.numerator*(den//v.denominator) for v in values]
    return nums,den


def restricted(columns):
    # Solve max sum x subject to Cx <= 1. Initial basis is the slack identity.
    n,m = len(columns),len(columns[0])
    rows = [[F(col[j]) for col in columns]+[F(i==j) for i in range(m)]+[F(1)]
            for j in range(m)]
    ids = [n+j for j in range(m)]
    obj = [F(1)]*n+[F(0)]*(m+1)
    for count in range(10000):
        pivot = next((k for k,v in enumerate(obj[:-1]) if v>0),None)
        if pivot is None:
            x = [F(0)]*n
            for idx,row in zip(ids,rows,strict=True):
                if idx<n:
                    x[idx] = row[-1]
            y = [-v for v in obj[n:-1]]
            scale = sum(x)
            check(scale==sum(y)==-obj[-1] and scale>0 and min(*x,*y)>=0,"duality")
            return [v/scale for v in x],[v/scale for v in y],1/scale,count
        _,_,pos = min((row[-1]/row[pivot],idx,i)
                      for i,(row,idx) in enumerate(zip(rows,ids,strict=True)) if row[pivot]>0)
        div = rows[pos][pivot]
        ids[pos] = pivot
        rows[pos] = [v/div for v in rows[pos]]
        for i,row in enumerate(rows+[obj]):
            if i==pos or row[pivot]==0:
                continue
            factor = row[pivot]
            for k,v in enumerate(rows[pos]):
                if v:
                    row[k] -= factor*v
    raise ValueError("pivot budget")


def joint(payoffs,action):
    return tuple(sum(v) for v in zip(*(panel[i] for panel,i in zip(payoffs,action,strict=True)),strict=True))


def dot(row,weights):
    return sum(a*b for a,b in zip(row,weights,strict=True))


def oracle(payoffs,y):
    weights,den = numbers(y)
    response = []
    score = 0
    for panel in payoffs:
        vals = [dot(row,weights) for row in panel]
        best = max(vals)
        response.append(vals.index(best))
        score += best
    return tuple(response),F(score,den)


def verify(payoffs,p,y,v):
    width = len(payoffs[0][0])
    check(sum(p.values())==sum(y)==1 and min(y)>=0 and min(p.values())>0,"distribution")
    check(len(y)==width and len(p)<=width,"support")
    expected = [F(0)]*width
    for key,prob in p.items():
        check(len(key)==len(payoffs) and all(0<=i<len(panel) for i,panel in zip(key,payoffs,strict=True)),
              "catalogue")
        for j,g in enumerate(joint(payoffs,key)):
            expected[j] += prob*g
    check(min(expected)==v,"primal")
    # Recheck the dual directly over each catalogue, without using the
    # pricing oracle's integer-scaled code or its returned indices.
    bound = sum(max(sum(a*y[j] for j,a in enumerate(row)) for row in panel) for panel in payoffs)
    check(bound==v,"dual")
    return expected


def solve(payoffs):
    shift = 1+sum(max(map(max,panel)) for panel in payoffs)
    active = [(0,)*len(payoffs)]
    steps = 0
    for count in range(2048):
        columns = [[shift-x for x in joint(payoffs,key)] for key in active]
        probs,y,t,n = restricted(columns)
        steps += n
        action,high = oracle(payoffs,y)
        v = shift-t
        check(high>=v,"oracle")
        if high==v:
            p = {k:z for k,z in zip(active,probs,strict=True) if z}
            verify(payoffs,p,y,v)
            return p,y,v,dict(active=len(active),pivots=steps)
        check(action not in active,"violated column already present")
        active.append(action)
    raise ValueError("iteration budget")


def round_tickets(p,slots=256):
    raw = {k:v*slots for k,v in p.items()}
    assigned = {k:v.numerator//v.denominator for k,v in raw.items()}
    order = sorted(raw,key=lambda k:(assigned[k]-raw[k],k))
    for k in order[:slots-sum(assigned.values())]:
        assigned[k] += 1
    tickets = {k:F(v,slots) for k,v in assigned.items() if v}
    check(sum(tickets.values())==1,"tickets")
    tv = sum(abs(v-tickets.get(k,0)) for k,v in p.items())/2
    return tickets,tv