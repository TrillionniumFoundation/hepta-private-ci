"""Verification windows, all fixed integer sum gates, and adaptive nominal cost components."""
from itertools import accumulate
from pathlib import Path
from typing import NamedTuple

from ..student_teacher_adaptive import menu as b

check,f,t,G,S,D,K=b.check,b.f,b.t,b.G,b.S,b.a.D,b.K
ZERO,FULL=tuple(b.ZERO),tuple(b.FULL)
R=2*K
N=2*R+1
HERE=Path(__file__).parent
NO,NOW,ONCE,TWICE,WINDOW,WAIT=range(6)
WIDTH=(16,48,96,160,256,384,512)
CENTERS=tuple(range(-512,513,8))
LEVELS=(10**8,11*10**7,2*10**8)
PRIMARY=LEVELS[1]
I_S=(2,3)


class Gate(NamedTuple):
    mode:int
    threshold:int=0
    left:int=0
    right:int=0


class Flow(NamedTuple):
    early:tuple
    ambiguous:tuple
    late:tuple


def legacy(code):
    return Gate(NO) if code==b.NO else Gate(NOW) if code==b.NOW else Gate(ONCE,code)


def delay(gate):
    if gate.mode!=WINDOW:
        return gate
    return Gate(WAIT,*gate[1:])


def immediate(gate):
    return Gate(ONCE,gate.threshold) if gate.mode==WINDOW else gate


def limit(gate,tick):
    return tick+int(gate.mode>=ONCE)+int(gate.mode>=TWICE)<=b.M


def suffix(row):
    check(len(row)==N and min(row)>=0 and sum(row)<=S)
    return list(reversed(list(accumulate(reversed(row)))))+[0]


def column(tail):
    return [tail[0]]*(N-1)+tail[:-1]+[0]*(N-1)


def adverse(cols,q):
    check(0<=q<=D and len(cols)==2)
    # The second contaminated report can always attain +R. Thresholds beyond it
    # are impossible even under arbitrary replacement.
    return [(q*S+(D-q)*max(x,y))//D if i<=2*(N-1) else 0
            for i,(x,y) in enumerate(zip(*cols,strict=True))]


def rates(row,col):
    check(len(row)==N and len(col)==3*N-2)
    product=f.f.d.mul(row,col)
    result=product[N-1:3*N-2]
    check(len(result)==2*N-1 and max(result)<=S*S)
    return [v//S for v in result]


def partial(row,col,s):
    pos=s+2*R+N-1
    return list(accumulate((row[i]*col[pos-i] for i in range(N)),initial=0))


def span(x,pad):
    check(0<=x<=S)
    return max(0,x*G//S-pad),min(G,-((-x*G)//S)+pad)


def combine(ordinary,peak,q):
    check(0<=ordinary<=peak<=S and 0<=q<=D)
    return (ordinary*(D-q)+peak*q)//D


def catalog(laws,thresholds,q):
    rows=[laws[k]["row"] for k in f.KINDS]
    tails=[suffix(row) for row in rows]
    cols=list(map(column,tails))
    robust=adverse(cols[2:],q)
    rho=[S-sum(row) for row in rows]
    pad=t.hi(2*b.a.EPS+b.Q(2*max(rho)+4,S))
    check(pad>=1 and max(thresholds)==R)
    output={
        Gate(NO):(ZERO,[Flow(ZERO,ZERO,ZERO)]*4),
        Gate(NOW):(FULL,[Flow(FULL,ZERO,ZERO)]*4)}
    for code,value in thresholds.items():
        output[Gate(ONCE,code)]=(tuple(f.worst(value,q)),[Flow(tuple(value[k]),ZERO,ZERO) for k in f.KINDS])
    normal=[rates(row,col) for row,col in zip(rows,cols,strict=True)]
    stress=[rates(rows[i],robust) for i in I_S]
    for pos in range(2*N-1):
        ordinary=max(side[pos] for side in stress)
        peak=robust[pos]
        output[Gate(TWICE,pos-2*R)]=(span(combine(ordinary,peak,q),pad),
                                    [Flow(ZERO,FULL,span(x[pos],pad)) for x in normal])
    for s in CENTERS:
        cum=[partial(row,col,s) for row,col in zip(rows,cols,strict=True)]
        extra=[partial(rows[i],robust,s) for i in I_S]
        for low in WIDTH:
            start=s-low+R
            for high in WIDTH:
                end=s+high+R
                check(0<start<end<N-1)
                value=max(tails[i][end]+(u[end]-u[start])//S for i,u in zip(I_S,extra,strict=True))
                stats=[Flow(span(tail[end],pad),span(tail[start]-tail[end],pad),
                            span((u[end]-u[start])//S,pad)) for tail,u in zip(tails,cum,strict=True)]
                output[Gate(WINDOW,s,s-low,s+high)]=(span(combine(value,S,q),pad),stats)
    return output


def replay_rate(gate,rows,q):
    # Used for fixed schedules outside the catalog and for a paid wait with no
    # second observation. It can only affect decisions on later boards.
    if gate.mode==ONCE and gate not in rows:
        gate=min(x for x in rows if x.mode==ONCE and x.threshold>=gate.threshold)
    if gate.mode!=WAIT:
        return rows[gate]
    w=Gate(WINDOW,*gate[1:])
    gate1=immediate(w)
    check(w in rows)
    risk,full=replay_rate(gate1,rows,q)
    values=[]
    for regular,all_yes in zip(rows[w][1],full,strict=True):
        left,right=all_yes.early,regular.early
        middle=(max(0,left[0]-right[1]),max(0,left[1]-right[0]))
        values.append(Flow(right,regular.ambiguous,middle))
    return risk,values
