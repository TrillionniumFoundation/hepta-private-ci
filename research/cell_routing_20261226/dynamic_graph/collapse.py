"""Eliminate all vector updates except local anchors from a fixed linear schedule."""
from bisect import bisect_right
from fractions import Fraction as Q


def demand(condition,message):
    if not condition:
        raise ValueError(message)


def edges(level):
    n=len(level)
    demand(n>0,"empty")
    for i,row in enumerate(level):
        demand(len(row)==2 and len(set(row))==2 and all(
            type(j) is int and 0<=j<n and j!=i for j in row),"edge")
    return n


def reverse(routes,rounds=12):
    """Map (level, local index) to its contribution. (-1,0) denotes zero."""
    demand(type(rounds) is int and rounds>=0 and len(routes)>0,"arguments")
    sinks=[]
    ops=[]
    def leaf(k,i):
        ops.append((k,i))
        return len(ops)-1
    zero=leaf(-1,0)
    for layer,graph in enumerate(routes):
        n=edges(graph)
        demand(layer==0 or n==len(sinks)*2,"width")
        local=[leaf(layer,i) for i in range(n)]
        clocks=[[0] for _ in graph]
        refs=[[sinks[i//2] if layer else zero] for i in range(n)]
        for tick in range(n*rounds):
            i=(tick+tick//n)%n
            parents=[]
            for j in graph[i]:
                point=max(tick-(tick+3*i+5*j)%4,0)
                pos=bisect_right(clocks[j],point)-1
                parents.append(refs[j][pos])
            refs[i].append(len(ops))
            clocks[i].append(tick+1)
            ops.append((local[i],*parents))
        sinks=[row[-1] for row in refs]
    credit=[Q() for _ in ops]
    for v in sinks:
        credit[v]+=Q(1,len(sinks))
    result={}
    for v in reversed(range(len(ops))):
        op=ops[v]
        if len(op)==2:
            result[op]=credit[v]
        else:
            a,b,c=op
            credit[a]+=credit[v]/2
            credit[b]+=credit[v]/4
            credit[c]+=credit[v]/4
    demand(min(result.values())>=0 and sum(result.values())==1,"probability")
    return result


def steady(graph):
    """Solve the transposed fixed point by exact Gaussian elimination."""
    n=edges(graph)
    a=[[Q(i==j) for j in range(n)]+[Q(1,2*n)] for i in range(n)]
    for i,pair in enumerate(graph):
        for j in pair:
            a[j][i]-=Q(1,4)
    for j in range(n):
        demand(a[j][j]>0,"pivot")
        a[j]=[x/a[j][j] for x in a[j]]
        for i in range(n):
            if i!=j and a[i][j]:
                a[i]=[x-a[i][j]*y for x,y in zip(a[i],a[j],strict=True)]
    q=[r[-1] for r in a]
    demand(sum(q)==1 and min(q)>=Q(1,2*n),"stationary")
    for j,p in enumerate(q):
        demand(p==Q(1,2*n)+sum(q[i]/4 for i,e in enumerate(graph) if j in e),"residual")
    return q


def summarize(q):
    n=len(q)
    return dict(tv=str(sum(abs(v-Q(1,n)) for v in q)/2),peak=str(max(q)),
                effective=str(1/sum(p*p for p in q)))
