"""Independent nominal and worst validation law for a published single or two-report action."""
from fractions import Fraction as Q
from itertools import accumulate

from ..student_teacher_adaptive import verify as v

r,S,G,K,R,W,check=v.r,v.S,v.G,v.K,v.R,v.W,v.check
T,D,E=v.v.DEN,v.v.D,v.v.E
NO,NOW,ONCE,TWICE,WINDOW,WAIT=range(6)
EMPTY=[0,0]
ONE=[G,G]


def read(totals):
    return [list(reversed(list(accumulate(reversed(row)))))+[0] for row in totals]


def index(j):
    return max(0,min(2*R+1,j+R))


def wrap(value,bound):
    return r.span((max(0,value-bound),min(1,value+bound)))


def full_precision(totals,tails,rule,q):
    """Two reports use full integer weights with one rational division at the end."""
    mode,h,left,right=rule
    if mode in (NO,NOW):
        active=ONE if mode==NOW else EMPTY
        return active,[(active,EMPTY,EMPTY)]*4
    if mode==ONCE:
        hit=r.gate(totals,h)
        return r.adverse(hit,q),[(v,EMPTY,EMPTY) for v in hit]
    check(mode in (TWICE,WINDOW,WAIT))
    if mode==TWICE:
        left,right=-R,R+1
    check(-R<=left<right<=R+1)
    hit=[tail[index(right)] for tail in tails]
    mid=[tail[index(left)]-tail[index(right)] for tail in tails]
    win=[0]*4
    den=D*T
    ordinary=[hit[i]*den for i in (2,3)]
    best=den if right<=R else 0
    for j in range(left,right):
        k=j+R
        if not totals[0][k]:
            continue
        if mode==WAIT:
            thresholds=[T*int(j>=h)]*4
            rate=den*int(j>=h)
        else:
            thresholds=[tail[index(h-j)] for tail in tails]
            rate=(D-q)*max(thresholds[2:])+q*T*int(h-j<=R)
        best=max(best,rate)
        for i,x in enumerate(thresholds):
            win[i]+=x*totals[i][k]
        for i in (2,3):
            ordinary[i-2]+=rate*totals[i][k]
    worst=wrap(Q((D-q)*max(ordinary)+q*T*best,den*den),2*E)
    if mode==WAIT:
        worst=r.adverse(r.gate(totals,h),q)
    statistics=[]
    for i in range(4):
        early=EMPTY if mode==TWICE else wrap(Q(hit[i],T),E)
        repeat=ONE if mode==TWICE else wrap(Q(mid[i],T),E)
        late=wrap(Q(win[i],T*T),2*E)
        statistics.append((early,repeat,late))
    return worst,statistics


def lengths(row,cap):
    # Group the entire reset mass before dividing. Fixed digit 240 exceeds 2*112.
    def packed(values):
        return int.from_bytes(b"".join(x.to_bytes(30,"big") for x in values),"big")
    def convolve(a,b):
        raw=(packed(a)*packed(b)).to_bytes(30*(len(a)+len(b)-1),"big")
        return [int.from_bytes(raw[j:j+30],"big") for j in range(0,len(raw),30)]
    kernel=row[R-cap+1:R+cap]
    high=[sum(row[R+y+1:]) for y in range(cap)]
    now=[S]*cap
    loss=S-sum(row)+1
    lo=hi=Q(0)
    total=[EMPTY]
    for n in range(63):
        lo+=max(0,Q(now[0],S)-n*E)
        hi+=min(1,Q(now[0]+n*loss,S)+n*E)
        total.append(r.span((lo,hi)))
        moved=convolve(kernel,now)
        now=[(moved[y+cap-1]+high[y]*now[0])//S for y in range(cap)]
    return total


def add(*args):
    return [sum(row[i] for row in args) for i in (0,1)]


def payment(arrivals,fees,stay,actions,statistics):
    primary=repeat=early=late=EMPTY
    for t,(z,stats) in enumerate(zip(actions,statistics,strict=True),1):
        accepted,pending,final=stats
        k=int(z[0]>=ONCE)
        hit=arrivals[t-1]
        if k:
            primary=add(primary,hit)
        repeat=add(repeat,r.combined(hit,pending))
        early=add(early,r.combined(r.combined(hit,stay[64-t-k]),accepted))
        late=add(late,r.combined(r.combined(hit,stay[62-t]),final))
    normal=fees[len(actions)-1]
    active=add(early,late)
    return dict(pilot=normal,primary=primary,repeat=repeat,early=early,late=late,active=active,
                sent=add(normal,primary,repeat,active))
