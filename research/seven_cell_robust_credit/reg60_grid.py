"""Exhaust the deterministic Q32 tournament by a prior projection and three tangent planes."""
from fractions import Fraction as F
from math import ceil,floor
import sys

from lineage_source import check,digest,wire
from reg57_math import H,Q,X,W,prior,worst,risk,enclose

CANDIDATE=(899105471,1879417721)


def certify():
    x=X
    r,t,lb,law=prior(x,W)
    m,b,n,beta,gamma=map(F,(law[k] for k in ("m","b","n","beta","gamma")))
    first,second=CANDIDATE
    low,upper,cert=worst(F(first,Q),F(second,Q))
    gap=upper-lb
    check(0<gap<F(1,10**12))
    # One A row has mass 1/2. Each split order has conditional mass b/2.
    losses=[b*(1-2*beta)/(2*Q),n*(2*gamma-1)/Q,b*(t-beta)/(2*Q)]
    check(gap<min(losses))
    # Both split predictions must now be the same tick T, and U=Q-T.
    def span(mu,weight):
        i=floor(mu*Q)
        def possible(k):
            return weight*(F(k,Q)-mu)**2<=2*gap
        check(possible(i))
        j=i
        while possible(i-1):
            i-=1
        while possible(j+1):
            j+=1
        check(0<i<j<Q//2)
        return i,j
    r0,r1=span(r,m)
    t0,t1=span(t,b+n)
    check(r1<t0)
    # At y=1/2 with duplicates, and at x or 1-x with maximally different B.
    half=risk(r,t,H,0)
    side=risk(r,t,x,x)
    g=(1-x)*(1-2*x)
    h=2*x*(1-x)
    j=x*(1-2*x)
    k=2*x*x
    gr=2*g*(r-x)
    gt=2*h*(t-x)
    gc=2*j*(t-x)+2*k*(t-1+x)
    check(gr>0 and gt>gc>0)
    dr=(r-H)/2
    dt=(t-H)/2
    # Deviations are in ticks. The tangent plane underestimates each quadratic.
    limit_d=Q*(upper-half)+dr*2*Q*r+dt*2*Q*t
    limit_s=Q*(upper-side)+gr*Q*r+(gt+gc)*Q*t
    check(dt<0)
    totals=[]
    traces=[]
    feasible=[]
    for sr in range(2*r0,2*r1+1):
        amin=max(2*t0,ceil((limit_d-dr*sr)/dt))
        amax=min(2*t1,floor((2*limit_s-gr*sr)/(gt+gc)))
        for st in range(amin,amax+1):
            totals.append((sr,st))
            for u in range(max(r0,sr-r1),min(r1,sr-r0)+1):
                v=sr-u
                last=min(t1,st-t0,floor((limit_s-gr*u-gc*st)/(gt-gc)))
                start=max(t0,st-t1,ceil((gr*v+gt*st-limit_s)/(gt-gc)))
                for i in range(start,last+1):
                    z=st-i
                    table=(u,i,v,z)
                    a0,b0,a1,b1=[F(p,Q) for p in table]
                    dup=sum((y-H)**2 for y in (a0,b0,a1,b1))/4
                    def loss(a,p,o):
                        return g*(a-x)**2+h*(p-x)**2+j*(o-x)**2+k*(o-1+x)**2
                    rx=loss(a0,b0,b1)
                    ry=loss(a1,b1,b0)
                    peak=max(dup,rx,ry)
                    traces.append([*table,str(peak)])
                    if peak<=upper:
                        feasible.append([*table,str(dup),str(rx),str(ry)])
    check(feasible)
    # Second pass. Either mirror-symmetric on both rows, or rejected by a
    # concrete duplicate-label distribution just to one side of the midpoint.
    final=[]
    excluded=[]
    for p,q,h0,h1,*_ in feasible:
        if (p,q)==(h0,h1):
            lo,hi,val=worst(F(p,Q),F(q,Q))
            final.append((lo,hi,p,q,val))
        else:
            def dup(y):
                return ((1-y)**2*(F(p,Q)-y)**2+
                        y*(1-y)*((1-F(q,Q)-y)**2+(F(h1,Q)-y)**2)+
                        y*y*(1-F(h0,Q)-y)**2)
            witness=max((dup(y),y) for y in (H-F(1,20000),H+F(1,20000)))
            check(witness[0]>upper)
            excluded.append([p,q,h0,h1,str(witness[1]),enclose(witness[0],witness[0])])
    final.sort()
    check(len(final)>=2 and final[0][1]<final[1][0])
    lo,hi,p,q,val=final[0]
    check(hi<upper and lo>lb)
    rivals=[dict(pair=[u,v],peak=cert2) for _,_,u,v,cert2 in final]
    return dict(optimal=[p,q],envelope=val,excluded=excluded,symmetric=rivals,upper=cert,candidate=CANDIDATE,prior_gap=str(gap),exclusions=list(map(str,losses)),
                outer=[r0,r1,t0,t1],box=((r1-r0+1)*(t1-t0+1))**2,
                sums=totals,tangent_count=len(traces),tangent_trace=digest(traces),feasible=feasible)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(certify()))
