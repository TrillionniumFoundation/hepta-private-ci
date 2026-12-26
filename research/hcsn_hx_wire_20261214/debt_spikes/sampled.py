"""Interval return proof of repeated, unidirectional triggering for contract A."""
import sys
sys.dont_write_bytecode = True
from collections import Counter
from functools import lru_cache
from math import comb
import json
from continuous import (Contract, I, S, HERE, one, zero, check, exp, d, beta, step, eps,
                        PHI0, delta, r, R, tax, a, sigma, bounds)
from hx_sampled import hermite, GRID

N = 1280
contract = Contract("A")
source = I(18,10)
target = I(65,100)
error = I.raw(-S//10**7,S//10**7)
weight = I.raw(195*S//100,205*S//100)
domain = I.raw(-125*S//100,125*S//100)
reset = I.raw(-43*S//100,24*S//100)


def positive_matrix(c,p):
    """Uniform contraction of the downstream gradient in diag(1,3)."""
    l = 1-step*(1+beta*c+target*p)
    b = step*eps*target*p
    h = 1-step*eps
    v = I(84,100)
    e11 = v-l*l-3*b*b
    e12 = -(step*l+3*b*h)
    e22 = 3*v-step*step-3*h*h
    det = e11*e22-e12*e12
    return min(e11.lo,det.lo)


def fourth(lo,hi):
    """Rigorous C'''' and P'''' enclosures on a small nonnegative interval."""
    x = I.raw(lo,hi)
    H = contract
    B, m, s = H.B,H.m,H.s
    C,P,c,p = H.channels(lo,hi)
    A,mu = sigma*sigma/2,a*sigma*sigma
    phi = PHI0*exp(-(x/s+a*s)*(x/s+a*s)/2)/(m*s)
    k = x/(s*s)+a
    density = (x*phi,(1-x*k)*phi,((x*k-2)*k-x/(s*s))*phi)
    def hjet(q):
        h = list(H.hit(x,q))
        for n in range(3):
            h.append((q*h[n]+exp(-m*q)*density[n]-mu*h[n+1])/A)
        return h
    f,g = hjet(zero),hjet(R)
    p4 = (f[4]-H.q*g[4])/(1-H.q)
    E = [B*C/(1-C),B*c/((1-C)*(1-C))]
    V = delta*B*exp(x)
    for n in range(3):
        src = V-H.D*f[n]+H.Q*g[n]
        if n==0:
            src = src-(1-tax)*R*H.y+H.y/m+H.D-I(1,m)
        E.append((r*E[n]-mu*E[n+1]-src)/A)
    out = [C,c]
    for n in range(2,5):
        out.append((E[n]-sum(comb(n,j)*E[j]*out[n-j] for j in range(1,n+1)))/(B+E[0]))
    return max(abs(t) for interval in (out[4],p4) for t in bounds(interval))


def analytic_checks():
    m4 = 0
    lower = positive_matrix(zero,zero)
    def verify(lo,hi):
        nonlocal m4,lower
        _,_,c,p = contract.channels(lo,hi)
        v = positive_matrix(c,p)
        if v<=0 or (1-step*(1+beta*c+target*p)).lo<=0:
            check(hi-lo>S//10**8,"exact contraction unresolved")
            mid=(lo+hi)//2
            verify(lo,mid)
            verify(mid,hi)
            return
        lower = min(lower,v)
        m4 = max(m4,fourth(lo,hi))
    for j in range(320):
        verify(j*domain.hi//320,(j+1)*domain.hi//320)
    # Hermite pointwise error M4/(384 GRID^4) on the nonnegative side.
    diff = I.raw(0,m4)/(384*GRID**4)
    # Centering at d can at most double the force error.
    shift = 2*step*(beta+source)*diff
    check(shift.hi*10<error.hi,"insufficient exact-curve error budget")
    return dict(max_fourth_scaled=m4, interpolation_error_upper=diff.hi,
                centered_update_error_upper=shift.hi, contraction_slack=lower)


@lru_cache(None)
def knot(i):
    x = i*S//GRID
    return contract.channels(x,x)


@lru_cache(None)
def segment(i):
    c,p,dc,dp = knot(i)
    C,P,dC,dP = knot(i+1)
    slack = S
    for u,v in ((dc,dp),(3*GRID*(C-c)-dc-dC,3*GRID*(P-p)-dp-dP),(dC,dP)):
        check(v.hi<=0,"debt loss slope")
        for gain in (source,target):
            check((1-step*(1+beta*u+gain*v)).lo>0,"monotone coordinate")
        slack = min(slack,positive_matrix(u,v))
    check(slack>0,"sampled contraction")
    return hermite(c,C,dc,dC),hermite(p,P,dp,dP),slack


def pair(t):
    if t<=0:
        return zero,one
    check(t<=domain.hi,"trajectory outside table")
    if t==domain.hi:
        return knot(N)[:2]
    i,rem = divmod(t*GRID,S)
    x = I.raw(rem,rem)
    return tuple(v+x*(b+x*(c+x*e)) for v,b,c,e in segment(i)[:2])


cd,pd = pair(d.lo)


@lru_cache(None)
def tanh_at(i):
    # Piecewise-constant outer enclosures, endpoints evaluated with intervals.
    if i<0:
        return -tanh_at(-i)
    e = exp(I(-2*i,512))
    return (1-e)/(1+e)


def activation(v):
    y = weight*v
    return I.raw(tanh_at(y.lo*512//S).lo,tanh_at(-(-y.hi*512//S)).hi)


def update(x,u,gain,stimulus):
    cl,pl = pair(x.lo)
    ch,ph = pair(x.hi)
    gl,gh = gain*(pl-pd),gain*(ph-pd)
    low = (1-step)*I.raw(x.lo,x.lo)+step*(d-beta*(cl-cd)-gl+u+stimulus)
    high = (1-step)*I.raw(x.hi,x.hi)+step*(d-beta*(ch-cd)-gh+u+stimulus)
    z = (1-step*eps)*u + step*eps*I.raw(gh.lo,gl.hi)
    return I.raw(low.lo,high.hi)+error,z+error


def advance(state,pulse=False):
    x,u,m,y,b = state
    x,u = update(x,u,source,I(3,38) if pulse else zero)
    y,b = update(y,b,target,I(45,100)*activation(m))
    m = I(35,100)*m+I(26,10)*(x-d)+error
    return x,u,m,y,b


def interval(lo,hi):
    return I.raw(lo*S//100, hi*S//100)


region = (interval(-39,-27), interval(-22,3), interval(-400,-100),
          interval(-50,50), interval(-32,5))


def inside(state):
    return all(r.lo<=v.lo and v.hi<=r.hi for r,v in zip(region,state))


def entry():
    box = (d,zero,zero,d,zero)
    events = {}
    for t in range(1,39):
        box = advance(box,pulse=(t==1))
        if t<15:
            check(box[0].lo>0,"premature source contact")
        if t<16:
            check(box[3].lo>0,"premature receiver contact")
        if t in (15,16,26,38):
            events[t] = list(map(bounds,box))
            if t==15:
                check(box[0].hi<0 and box[3].lo>0,"source down")
            if t==16:
                check(box[3].hi<0,"receiver down")
            if t==26:
                check(box[0].lo>0 and box[3].lo>0,"recovery")
    check(inside(box),"joint entry")
    return events


def split(v,n):
    edges = [v.lo+(v.hi-v.lo)*j//n for j in range(n+1)]
    return [I.raw(l,h) for l,h in zip(edges,edges[1:])]


def prove():
    check(S%GRID==0 and S%512==0,"exact grid")
    analytic = analytic_checks()
    slack = min(segment(i)[2] for i in range(N))
    check(positive_matrix(zero,zero)>0,"plateau contraction")
    y,b = update(domain,reset,target,interval(-45,45))
    check(domain.lo<y.lo and y.hi<domain.hi and reset.lo<b.lo and b.hi<reset.hi,
          "receiver invariant rectangle")
    first = entry()
    returns = Counter()
    neg,up_src,up_rec = -S,S,S
    for x in split(region[0],8):
        for u in split(region[1],100):
            state = (x,u,*region[2:])
            for t in range(1,26):
                state = advance(state)
                if t==6:
                    neg=max(neg,state[3].hi)
                    check(state[3].hi<0,"receiver down in cycle")
                if t==15:
                    up_src=min(up_src,state[0].lo)
                    up_rec=min(up_rec,state[3].lo)
                    check(min(up_src,up_rec)>0,"joint up in cycle")
                if t>=23 and inside(state):
                    returns[t]+=1
                    break
            else:
                raise ArithmeticError(("return failed", bounds(x),bounds(u),list(map(bounds,state))))
    return dict(scale=S,analytic=analytic,contract="A",segments=N,hermite_contraction_slack=slack,
                weight=bounds(weight),error_per_coordinate=error.hi,region=list(map(bounds,region)),
                entry=first,boxes=800,returns=dict(returns),receiver_at_6_upper=neg,
                source_at_15_lower=up_src,receiver_at_15_lower=up_rec)


if __name__=="__main__":
    result = prove()
    print(result)
    (HERE/"sampled.json").write_text(json.dumps(result,indent=2)+"\n")
