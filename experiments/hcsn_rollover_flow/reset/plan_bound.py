"""Uniform finite-horizon return from every proved phase. Exact rational bounds."""
from fractions import Fraction as Q
from pathlib import Path
from math import ceil,floor,isqrt
import json
import sys
from functools import lru_cache

from implicit import finite as F, tube as T
from implicit.certify import bern,grid
from reset.certify import DS,DH,DU,MECH
from overwrite.certify import energy,quiet_metric
from graded.refine import decimal

A,B,MU,NU=T.A,T.B,T.MU,T.NU
rho=1-NU
cap=Q(".528")
a,b=Q("-.04"),Q(".56")
R=T.R0
PREC=10**9


def cover():
    # Keep each correlated start box, rather than taking extrema over all phases.
    limits=[]
    def check(cur):
        s,h,v=cur
        u=Q(sum(abs(x) for x,y in v),T.SCALE)
        w=Q(sum(abs(y) for x,y in v),T.SCALE)
        limits.append((s-u-DS,s+u+DS,h-w-DH,h+w+DH))
    low=Q(0),T.R0,[(T.integer(T.REST_S),0),(0,T.integer(T.REST_H))]
    check(low)
    cur=F.push(low,-Q(1,2),T.PULSE_WIDTH)
    for j in range(1,104):
        check(cur)
        if j<103:
            cur=F.push(cur)
    dx=T.RADIUS/T.STRIPS
    for i in range(T.STRIPS):
        center=-T.RADIUS+(2*i+1)*dx
        cur=(T.CENTER+center,T.I0+T.SLOPE*center,
             [(T.integer(dx),T.integer(dx*T.SLOPE)),(0,T.integer(T.WIDTH))])
        check(cur)
        for j in range(1,152):
            cur=F.push(cur)
            check(cur)
    assert len(limits)==3144
    # Round the two lower coordinates down to .02 and .01. Maximize the
    # initial h separately on each cell. Skip empty cells.
    cells={}
    for s,t,h,q in limits:
        assert -b<s<=t<Q(".246") and Q(".118")<h<=q<Q(".298")
        key=(Q(floor(50*s),50),Q(floor(100*h),100))
        cells[key]=max(cells.get(key,0),Q(ceil(PREC*q),PREC))
    return cells


def risk(x):
    return T.field(x)[1]


def drive(s,h,target):
    c,r,_,_=T.field((s+target)/2)
    return (target-s)/(2*A)+c+(r-h)/(1+B)


@lru_cache(maxsize=None)
def bound_step(s,h,u,side):
    # The command reaching a given fast successor is strictly increasing.
    # Check a floating proposal by exact substitution. Binary search otherwise.
    lo,hi=-2*PREC,2*PREC
    assert drive(s,h,Q(-2))<u<drive(s,h,Q(2))
    while hi-lo>1:
        m=(lo+hi)//2
        if drive(s,h,Q(m,PREC))<=u:
            lo=m
        else:
            hi=m
    return Q(lo if side<0 else hi,PREC)


def interval():
    # For all candidate target levels, the first 65 controlled states stay
    # in the same box. The two endpoint trajectories have one-sided bounds.
    for i,(_,r,dc,dr) in enumerate(T.POLY):
        if grid(i+1)<-b or grid(i)>b:
            continue
        assert min(bern(r))>0 and max(bern(r))<Q(".79")
        assert max(bern(dr))<0 and min(bern(dr))>=-Q("1.443")
    assert T.B==Q(".00675") and F.LO==Q(".895") and F.HI==Q("1.291")
    assert 1<F.HI<2 and 0<F.LO<1
    # The two saturations cannot push the state out at either face.
    assert drive(-b,0,-b)<cap and drive(b,Q(".4"),b)>-cap
    low=-b
    low_target=Q(".246")
    high=Q(".298")
    # x=-.04. Upper end is max(x, s_next(-cap)).
    for _ in range(8):
        low=min(a,bound_step(low,0,cap,-1))
        low_target=max(a,bound_step(low_target,Q(".4"),-cap,1))
        high=rho*high+NU*Q(".79")
        assert high<Q(".4")
    assert low==a and low_target==a
    assert -cap<drive(a,Q(".4"),a) and drive(a,0,a)<cap
    assert risk(a)<Q(".4")
    # At least 57 constant-target steps. Even ignoring the last two
    # nonnegative risk terms, the final h is above rest.
    lower=rho**2*(1-rho**57)*risk(a)
    # Include the slow-state floor already available at step 8.
    lower+=rho**67*Q(".118")
    assert lower>R
    return lower


def endpoint(cells,xmax):
    # Push a lower bound for s and a separate upper bound for h.
    floor_s=Q(".50")
    assert rho**65*Q(".118")>Q(".046")
    assert drive(floor_s,Q(".046"),floor_s)<cap
    results=[]
    for (s0,h0),top in sorted(cells.items()):
        s=s0
        for j in range(10):
            lo=min(xmax,bound_step(s,h0*rho**j,cap,-1))
            top=rho*top+NU*risk((lo+s)/2)
            s=lo
        assert s>=floor_s
        upper=rho**55*top+(1-rho**55)*risk(floor_s)
        upper=rho*upper+NU*risk(Q(".7")*floor_s)
        upper=rho*upper+NU*risk(Q(".2")*floor_s)
        results.append((upper,s0,h0))
    peak,x,z=max(results)
    assert peak<R-Q(".00025")
    return peak,x,z


def fast():
    # Once in [-.04,.5], any stationary fast target can be held.
    xmax=Q(".50")
    low,high=Q(".046"),Q(".4")
    assert rho**10*Q(".298")+(1-rho**10)*Q(".79")<Q(".360133")<high
    assert low<rho**65*Q(".118") and risk(a)<high
    peak=0
    slope=Q(10)
    for i,(K,r,_,dr) in enumerate(T.POLY):
        if grid(i+1)<a or grid(i)>xmax:
            continue
        left,right=max(a,grid(i)),min(xmax,grid(i+1))
        for w in (left,right):
            for k in (min(bern(K)),max(bern(K))):
                for value,h in ((min(bern(r)),high),(max(bern(r)),low)):
                    peak=max(peak,abs(w*k+(value-h)/(1+B)))
        slope=min(slope,-max(bern(dr)))
    assert peak<cap and slope>0
    # Inward motion on either side of the target, including starts below a.
    for i,(K,r,_,_) in enumerate(T.POLY):
        if grid(i+1)<-b or grid(i)>a:
            continue
        top=min(a,grid(i))
        assert top*min(bern(K))+max(bern(r))/(1+B)+Q(1,256)*Q("1.25")<cap
    s,t=-b,Q(".246")
    for _ in range(10):
        s=min(xmax,bound_step(s,low,cap,-1))
        t=max(a,bound_step(t,high,-cap,1))
    assert s==xmax and t==a
    # At least steps 11 through 65 have exact midpoints equal to x.
    minimum=rho**2*(1-rho**55)*slope
    assert minimum>Q(".002")
    assert Q("1.443")*(1-rho**67)*(xmax-a)/2**27<Q("3.456e-9")
    return dict(hold_bound=decimal(peak),slope_floor=decimal(minimum,True),
                entering=10,halvings=27)


def finish():
    # Continuity suffices. Clip between the two extreme fast successors.
    # Bound sensitivity to the target level via the implicit derivatives.
    u=v=Q(0)
    for i in range(67):
        if i==65:
            du=Q(".4")*u
        elif i==66:
            du=Q(0)
        else:
            du=max(1,(2/F.LO-1)*u+2*MU/F.LO*v)
        v=rho*v+NU*Q("1.443")*(u+du)/2
        u=du
    residual=Q("1e-8")
    assert (b-a)*v/2**52<residual
    # At a solution, bound previous slow coordinates from the final value.
    hi=(R+residual)/rho**2
    lo=(R-residual-(1-rho**2)*Q(".79"))/rho**2
    assert lo>0 and hi<Q(".13")
    # Commands of the last two steps decrease with s65 and h by the
    # global channel slope bounds from F.arithmetic().
    assert -Q(".6")/(2*A)+Q(".7")*Q("1.287")<0
    assert -Q(".4")/(2*A)+Q(".2")*Q("1.287")<0
    last=max(abs(drive(t,h,y)) for s in (a,b) for h in (lo,hi)
             for t,y in ((s,Q(".4")*s),(Q(".4")*s,Q(0))))
    assert last<cap

    # Track the precomputed fast positions using fresh noisy measurements.
    fast=MECH+F.LOCAL
    assert DS<fast and b+fast+DS<F.S_BOUND
    slow=DH
    maxslow=DH
    for _ in range(67):
        slow=rho*slow+NU*Q("1.443")*fast+F.LOCAL
        maxslow=max(maxslow,slow)
    assert Q(".4")+maxslow+DH<F.H_BOUND
    applied=cap+(fast+DS)*(1/(2*A)+(Q("1.287")+Q("1.443"))/2)+(maxslow+DH)/(1+B)+DU
    assert applied<F.U_BOUND
    h=slow+residual
    norm=max(energy(quiet_metric(),s,t) for s in (-fast,fast) for t in (-h,h))
    assert norm<T.REST_S**2
    return dict(sensitivity=decimal(v),residual=str(residual),last_drive=decimal(last),
                max_actual_drive=decimal(applied),fast=decimal(fast),slow=decimal(h),
                norm_upper=(isqrt(floor(norm*10**24))+1)/10**12)


def check():
    T.certificate()
    F.arithmetic()
    T.smooth()
    boxes=cover()
    left=interval()
    right,x,z=endpoint(boxes,b)
    quick=fast()
    r,_,_=endpoint(boxes,Q(".50"))
    quick["right_margin"]=decimal(R-r,True)
    result=finish()
    return dict(horizon=67,quick=quick,initial_boxes=3144,grouped=len(boxes),left_margin=decimal(left-R,True),
                right_margin=decimal(R-right,True),worst_corner=[str(x),str(z)],track=result)


if __name__=="__main__":
    assert __debug__
    data=check()
    path=Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        path.write_text(json.dumps(data,indent=2)+"\n")
    assert json.loads(path.read_text())==data
    print(data)
