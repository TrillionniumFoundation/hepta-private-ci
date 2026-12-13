"""Exact rational recovery certificates after charge.readout; no replay data needed."""
from dataclasses import dataclass
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path
import json
import sys

from graded.refine import decimal
from implicit import finite as F, tube as T
from implicit.certify import bern, grid
from charge import bound as C

A,B,NU=T.A,T.B,T.NU
DT,RHO=2*A,1-NU
OBS,CONTROL,XERR,STEP=Q("1e-10"),Q("1e-10"),Q("1e-10"),Q("1e-11")
CAP=Q(".53")
SLOPE=Q(".895")
LR,LD=Q("1.443"),Q("1.1")
WINDOW=Q(".316")
ITERS=32


def R(x):
    return T.field(x)[1]-T.R0


def D(x):
    return T.field(x)[0]+R(x)/(1+B)


def drive(s,g,t):
    return (t-s)/DT+D((s+t)/2)-g/(1+B)


@dataclass(frozen=True)
class Schedule:
    n:int
    s:Q
    g:Q
    lo:Q
    hi:Q
    top:Q=Q(1)

    @property
    def factors(self):
        if self.top==1:
            return (Q(1),)*(self.n-1)+(Q(0),)
        return (Q(1),)+(self.top,)*(self.n-3)+(Q(1),Q(0))

    @property
    def weights(self):
        prev=Q(0)
        for i,t in enumerate(self.factors):
            yield NU*RHO**(self.n-i-1),(prev+t)/2
            prev=t

    def end(self,s,g,x):
        val=RHO**self.n*g
        for i,(w,t) in enumerate(self.weights):
            val+=w*R(t*x+(s/2 if i==0 else 0))
        return val

    def initial_g(self,s,x):
        return -self.end(s,Q(0),x)/RHO**self.n

    def solve(self,s,g):
        """Exact-sign bisection for rational observations of s and h-r0."""
        s,g=Q(s),Q(g)
        if abs(s)>self.s+OBS or abs(g)>self.g+OBS:
            raise ValueError("Observation outside the certified box")
        a,b=self.lo,self.hi
        for _ in range(ITERS):
            mid=(a+b)/2
            if self.end(s,g,mid)>0:
                a=mid
            else:
                b=mid
        return (a+b)/2


def scheme(n,radius,small=False):
    return Schedule(n,Q(".003" if small else ".023"),Q(".002" if small else ".021"),
                    -Q(radius),Q(radius))


MODES=(scheme(22,".115"),scheme(19,".115"),scheme(15,".18"),scheme(14,".21"),
       Schedule(13,Q(".023"),Q(".021"),Q("-.1"),Q(".21"),Q(3,2)),
       scheme(3,".115",True),scheme(2,".21",True))


def upper(x):
    return decimal(x,places=20)


def lower(x):
    return decimal(x,True,20)


@lru_cache(None)
def dmax(width):
    """Value at each cell midpoint plus the verified derivative times half-width."""
    assert width<=WINDOW
    vals=[]
    for j in range(len(T.POLY)):
        left,right=max(-width,grid(j)),min(width,grid(j+1))
        if left<=right:
            vals.append(abs(D((left+right)/2))+LD*(right-left)/2)
    return max(vals)


def shared():
    assert DT==Q(".45") and B==Q(".00675") and RHO==(1-B)/(1+B)
    assert F.LOCAL==STEP and F.U_BOUND==CAP
    T.smooth()
    F.quiet()
    local=C.pieces(WINDOW)
    slopes=[u+v/(1+B) for _,_,dc,dr in local for u,v in zip(bern(dc),bern(dr))]
    risks=[x for _,_,_,dr in local for x in bern(dr)]
    assert max(map(abs,slopes))<LD
    assert -LR<min(risks) and max(risks)<-Q(".05")
    assert LD/2<1/DT
    # Local two-read observer under a separately recorded issued command.
    gain=(1-B)/DT
    sense=C.SENSOR
    act=Q("1e-12")
    obs_math=Q("1e-13")
    # m before output rounding is based on the true, unrounded successor.
    err=(LR+(1-B)*Q("1.3"))*(sense+STEP/2)+gain*(2*sense+STEP)+(1-B)*act+STEP+obs_math
    assert all(max(map(abs,bern(c)))<Q("1.3") for _,_,c,_ in local)
    assert sense<OBS and err<OBS
    # A fresh drive calculation from current observations prevents fast error accumulation.
    eu=(1/DT+LD/2+1/(1+B))*OBS+CONTROL
    eta=A*eu/SLOPE
    es=2*eta+STEP
    assert es<Q("3e-10")
    assert 2*Q(".21")/2**(ITERS+1)<XERR
    return dict(rho=str(RHO),steps_bisection=ITERS,observation=str(OBS),control=str(CONTROL),
                target_error=str(XERR),coordinate=str(STEP),observer_upper=upper(err),
                fast_tracking=upper(es),midpoint_error=upper(eta),
                derivative_D=upper(max(map(abs,slopes))),min_abs_r_prime=lower(-max(risks))),eta,es


def certify(m,eta,es):
    n=m.n
    s,g=m.s+OBS,m.g+OBS
    x=max(abs(m.lo),abs(m.hi))
    seq=m.factors
    assert len(seq)==n and seq[-2:]==(1,0) and seq[0]==1
    assert min(seq)>=0 and max(seq)==m.top
    assert all(w>0 and a>0 for w,a in m.weights)
    assert sum(w for w,a in m.weights)==1-RHO**n
    weight=sum(w*a for w,a in m.weights)
    if m.top==1:
        assert sum(w for w,a in list(m.weights)[1:-1])==RHO-RHO**(n-1)
        assert weight==(1-RHO**n)-NU*(1+RHO**(n-1))/2
    # Strict monotonicity, worst endpoints, and a sign-error budget for bisection.
    pos=m.end(s,-g,m.lo)
    neg=-m.end(-s,g,m.hi)
    assert min(pos,neg)>0
    dx=Q(".05")*weight
    assert (m.hi-m.lo)/2**(ITERS+1)+Q("1e-14")/dx < XERR
    # Compare to the exact solution for the original, observed starting pair.
    xt=m.top*XERR
    err_m=(max(OBS,xt+es)+xt)/2+eta
    em=LR*err_m+STEP/NU
    def slow_error(k):
        return RHO**k*OBS+(1-RHO**k)*em
    eg=slow_error(n)
    assert eg<Q("5e-10")
    quiet=2*es+6*eg
    q=es/DT+C.RATIO*eg
    assert quiet<T.REST_S and q<Q("1e-9")
    # Invariant region for slow state and domain of all estimates/true roots.
    radius=m.top*x+es+OBS+eta+Q("1e-9")
    assert max(s,radius)<WINDOW<F.S_BOUND
    risk=max(abs(R(radius)),abs(R(-radius)))
    slow=m.g+(1-RHO**n)*(risk+STEP/NU)
    assert abs(T.R0)+slow+OBS<F.H_BOUND
    # At the exact root, ghat=initial_g(shat,x). The first command decreases
    # in shat and increases in x. This avoids paying for impossible corners.
    assert 1/DT-LD/2-LR*weight/(RHO**n*(1+B))>0
    umin=drive(s,m.initial_g(s,m.lo),m.lo)
    umax=drive(-s,m.initial_g(-s,m.hi),m.hi)
    first=max(abs(umin),abs(umax))+(1/DT+LD/2)*XERR+CONTROL
    # Mid-run commands use the same approximate x at both ends of each step.
    middle=Q(0)
    for prev,nxt in zip(seq,seq[1:-1]):
        mid=(prev+nxt)*x/2+(es+OBS)/2
        u=(abs(prev-nxt)*x+es+OBS)/DT+dmax(mid)+(slow+OBS)/(1+B)+CONTROL
        middle=max(middle,u)
    # Nominal g before the final command is constrained by nominal g_N=0.
    terminal_g=NU/RHO*max(abs(R(-x/2)),abs(R(x/2)))+slow_error(n-1)+OBS
    lim=x+es+OBS
    last=max(abs(drive(t,0,0)) for t in (-lim,lim))+terminal_g/(1+B)+CONTROL
    peak=max(first,middle,last)
    assert peak<CAP,(n,float(first),float(middle),float(last))
    # Point witness and independent substitution on the worst right-end corner.
    example=m.solve(-m.s,m.g)
    prev,h=-m.s,m.g
    for t in seq:
        nxt=t*example
        h=RHO*h+NU*R((prev+nxt)/2)
        prev=nxt
    assert prev==0 and h==m.end(-m.s,m.g,example)
    assert abs(h)<=weight*LR*(m.hi-m.lo)/2**(ITERS+1)
    return dict(steps=n,example_x=str(example),initial_s=str(m.s),initial_g=str(m.g),bracket=[str(m.lo),str(m.hi)],
                middle_factor=str(m.top),positive_at_left=lower(pos),abs_negative_at_right=lower(neg),
                slope_floor=lower(dx),root_error_by_exact_sign=upper((m.hi-m.lo)/2**(ITERS+1)),
                peak_s=upper(radius),peak_g=upper(slow),drive_first=upper(first),
                drive_middle=upper(middle),drive_last=upper(last),peak_drive=upper(peak),
                final_s=upper(es),final_g=upper(eg),quiet_norm=upper(quiet),charge=upper(q))


def impossibility():
    # Worst corner (-S,+G). Each bounded fast path has r(mid) >= that
    # of the path at the upper cap. This even rules out nonconstant targets.
    cap_tests=[]
    for n,s,g,x in [(18,".023",".021",".115"),(2,".003",".002",".115"),
                    (14,".023",".021",".18"),(13,".023",".021",".21")]:
        # Permit an additional 3e-10 on every intermediate cap, a final ellipse
        # instead of an exact zero, and arbitrary coordinate error at every step.
        best=Q(1)
        for k in range(1,n+1):
            value,prev=Q(g),-Q(s)
            for i in range(1,k+1):
                nxt=Q(x)+Q("3e-10") if i<k else T.REST_S
                mid=(prev+nxt+STEP)/2
                assert abs(mid)<WINDOW
                value=RHO*value+NU*R(mid)-STEP
                prev=nxt
            best=min(best,value)
        assert best>T.REST_H
        cap_tests.append(dict(through_steps=n,radius=x,s=s,g=g,min_slow=lower(best)))
    # For arbitrary paths in the interpolation domain with only the drive bounded,
    # the full-box corner needs at least 13 steps even to enter the quiet ellipse.
    s,g=Q("-.023"),Q(".021")
    rmin=min(x for _,r,_,_ in T.POLY for x in bern(r))
    assert rmin>-Q("1e-12")
    def base(n):
        return RHO**n*g+(1-RHO**n)*(rmin-T.R0-STEP/NU)
    assert min(base(n) for n in range(1,12))>T.REST_H
    # First midpoint via forward root; last via inverse root from an ellipse.
    m1,mn=Q(".114"),Q(".15")
    assert m1+A*D(m1)>s+T.MU*g+A*CAP
    rev=A/(1-B)
    for _,_,dc,dr in T.POLY:
        assert min(1-A*c-rev*r for c,r in zip(bern(dc),bern(dr)))>0
    assert mn-A*T.field(mn)[0]-rev*R(mn)>T.REST_S+STEP+rev*(T.REST_H+STEP)+A*CAP
    def floor_r(m):
        return min(x for j,(_,r,_,_) in enumerate(T.POLY) if grid(j)<=m for x in bern(r))
    first,last=floor_r(m1),floor_r(mn)
    worst=base(12)+NU*(RHO**11*(first-rmin)+(last-rmin))
    assert worst>T.REST_H
    assert RHO*Q(".002")+NU*(rmin-T.R0)-STEP>T.REST_H
    return dict(capped_ellipse=cap_tests,full_after_11=lower(base(11)),
                first_r_min=lower(first),last_r_min=lower(last),full_after_12=lower(worst),
                small_after_1=lower(RHO*Q(".002")+NU*(rmin-T.R0)-STEP))


def verify():
    common,eta,es=shared()
    cases=[certify(m,eta,es) for m in MODES]
    limits=impossibility()
    tail,_=C.proof()
    assert Q(tail["controlled_tail_fast"])<Q(".023") and Q(tail["tail_slow_offset"])<Q(".021")
    return dict(table=tail["table"],common=common,cases=cases,limits=limits)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to check the inequalities")
    data=verify()
    path=Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        path.write_text(json.dumps(data,indent=2)+"\n")
    assert data==json.loads(path.read_text())
    print(json.dumps(data,indent=2))
