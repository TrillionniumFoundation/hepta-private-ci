"""One frozen leader. Certified singletons and a fast one-parameter lower bound.
The restricted family need not attain the global optimum. Pure standard library.
"""
from command_capacity import _check,_int,_row,_base,_merged,_least

def sweep(bias,leader,protected,candidates,Q=2**31,S=2**24,radius=None):
    b=tuple(map(_int,bias));m=len(b)
    Q=_int(Q); S=_int(S); a=_int(leader)
    _check(1<=m<=10 and 0<=a<m and 0<Q<=2**31 and 0<S<=2**24 and max(map(abs,b))<=Q,'domain')
    R=2*Q if radius is None else _int(radius)
    _check(0<=R<=2*Q,'radius')
    P=[_row(q,m,S) for q in protected]
    C=[_row(q,m,S) for q in candidates]
    _check(all(j==a and max(w)<=0 for j,w in P),'protection must keep original leader')
    _check(all(j!=a and w[a]>0 and all(v<=0 for i,v in enumerate(w) if i!=a)
               for j,w in C),'only frozen runner-up')
    L=[max(-Q-u,-R) for u in b]
    H=[min(Q-u,R) for u in b]
    U=[h-L[a] for h in H]; U[a]=0
    for _,w in P:
        U=[min(u,-x) for u,x in zip(U,w)]
    floor=max(l-u for l,u in zip(L,U))
    cap=[min(u,h-floor) for u,h in zip(U,H)]
    _check(cap[a]==0 and min(cap)>=0 and floor<=0,'relative limits')
    events={};intervals={}
    for r,(j,w) in enumerate(C):
        left=w[a]
        if left>cap[j]:continue
        right=min((cap[j]-w[i] for i in range(m) if i!=a and cap[i]+w[i]>cap[j]),
                  default=max(cap))
        _check(left<=cap[j]<=right,'nonempty interval')
        intervals[r]=(left,right)
        events[left]=events.get(left,0)+1
        events[right+1]=events.get(right+1,0)-1
    best=0;count=0;t=0
    for v,change in sorted(events.items()):
        count+=change
        if count>best:t,best=v,count
    dx=[min(v,t) for v in cap]
    z=min(0,min(h-x for h,x in zip(H,dx)))
    d=[z+x for x in dx]
    _check(all(l<=x<=h for l,x,h in zip(L,d,H)),'box')
    ids=[i for i,(lo,hi) in intervals.items() if lo<=t<=hi]
    def hit(j,w,dd):return all(x+v<=dd[j] for x,v in zip(dd,w))
    _check(len(ids)==best and all(hit(j,w,d) for j,w in P) and
           ids==[i for i,(j,w) in enumerate(C) if hit(j,w,d)],'sweep witness')
    # Canonicalize all selected constraints. A smaller solution can fix extra rows.
    F=_merged(_base(b,Q,R),P+[C[i] for i in ids])
    _check(F is not None,'closure')
    winner,rad=_least(F,b)
    dd=[v-u for u,v in zip(b,winner)]
    actual=[i for i,(j,w) in enumerate(C) if hit(j,w,dd)]
    _check(set(ids)<=set(actual)<=set(intervals),'canonical witness')
    return dict(bias=winner,radius=rad,accepted=actual,lower=len(actual),upper=len(intervals),
                optimal=len(actual)==len(intervals),individual=len(intervals),
                individual_ids=list(intervals),intervals=intervals,sweep_count=best,
                sweep_bias=[v+x for v,x in zip(b,d)],threshold=t,relative_cap=cap)
