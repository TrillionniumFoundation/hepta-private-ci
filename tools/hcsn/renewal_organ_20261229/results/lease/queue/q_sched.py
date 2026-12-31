"""Finite queue game. Previous decisions affect later busy times."""
from fractions import Fraction as F
import numpy as np
from q_core import need
from q_math import S
INF=8*S
# Absolute implementation budget, in score ticks.
GUARD=1<<12
def busy(code,d,i,start=1):
    return start if i<2 else (code>>(d-i//2))&1
def potential(d,C,start,ban,prices,record=0):
    n=2*d;size=1<<d;M=C+1
    # terminal debt, current debt, word, head. All starting debts admitted.
    shape=(M,M,size,2)
    cost=np.zeros(shape,dtype='i8')
    if record:
        path=np.zeros(shape,dtype='i8')
    for i in range(n):
        now=cost+prices[i]
        nxt=np.full(shape,INF,dtype='i8')
        if record:later=np.zeros(shape,dtype='i8')
        active=np.full(size,bool(start))if i<2 else ((np.arange(size)>>(d-i//2))&1).astype(bool)
        for q in range(M):
            # An off or blocked offer leaves no optional work.
            for target,to,allowed in ((0,max(0,q-1),np.ones(size,bool)),(1,q,~active),(1,q+1,active)):
                if to>C or (target and to>q and (ban>>i)&1):continue
                z=(now[:,q]<nxt[:,to])&allowed[None,:,None]
                nxt[:,to]=np.where(z,now[:,q],nxt[:,to])
                if record:later[:,to]=np.where(z,path[:,q]|(target<<i),later[:,to])
        cost=nxt
        if record:path=later
    ix=np.arange(M)
    return cost[ix,ix],(path[ix,ix]if record else None)
def pricebook(table,r,C):
    boxes=table.queue_table(r,C)
    return {d:(A,[table.term(D[j],boxes[len(D)-j])for j in range(len(D))])
        for d,(A,D)in table.rows.items()}
def rebuild(d,code,start,N,offers,C,ban):
    # For identical offers and final debt there can be multiple initial debts.
    for first in range(C+1):
        q=[first];mask=0
        for j in range(2*d):
            b=busy(code,d,j,start)
            srv=(offers>>j)&1
            if srv and b and ((ban>>j)&1):break
            p=max(0,q[-1]+srv*(1+b)-1)
            if p>C:break
            if srv and b:mask|=1<<j
            q.append(p)
        if len(q)==2*d+1 and q[-1]==N:yield q,mask
def solve(book,C,ban=0):
    worst=None;cnt=0;ties=0
    for d,(a,price)in book.items():
        both=[];margins=[]
        for s in (1,0):
            z=potential(d,C,s,ban,price)[0]+a
            both.append(z)
            v=int(z.min())
            if worst is None or v<worst[0]:
                worst=(v,d,s,*map(int,np.unravel_index(np.argmin(z),z.shape)))
        bottom=np.minimum(*both).min(axis=0)
        cnt+=int((bottom<-(GUARD+80)).sum())
        ties+=int(((bottom>=-(GUARD+80))&(bottom<=GUARD)).sum())
    v,d,s,N,code,head=worst
    a,price=book[d]
    z,p=potential(d,C,s,ban,price,1)
    offers=int(p[N,code,head])
    for q,mask in rebuild(d,code,s,N,offers,C,ban):
        val=int(a[code,head])+sum(int(z[N,j,code,head])for z,j in zip(price,q))
        if val==v:break
    else:raise ValueError('missing route')
    return dict(bound=v,depth=d,initial_active=s,debt=q,code=code,head=head,
           offers=offers,heavy=mask,unsafe_endpoints=cnt,unresolved=ties,
           worst_lower=v/S,worst_upper=(v+80)/S,ok=bool(v>GUARD))
def cuts(book,C,periodic=False):
    # Demand paths which fail force an intersection with a heavy launch time.
    clauses=[];witness=[];masks=np.arange(1<<(14 if periodic else 16))
    order=np.array(sorted(masks.tolist(),key=lambda k:(k.bit_count(),k)))
    while len(order):
        p=int(order[0]);ban=p|((p&3)<<14)if periodic else p
        case=solve(book,C,ban)
        if case['ok']:return dict(ban=ban,period=14 if periodic else 16,rejections=p.bit_count(),safe=case,
                                 clauses=clauses,negative=witness)
        need(case['bound'] < -(GUARD+80),'uncertain counterexample')
        heavy=case['heavy']
        need(not (heavy&ban) and heavy>0,'empty conflict')
        if periodic:heavy=(heavy&0x3fff)|(heavy>>14)
        order=order[(order&heavy)>0]
        clauses.append(heavy);witness.append(case)
    raise ValueError('no calendar')
