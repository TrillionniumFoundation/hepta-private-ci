"""Rational bounds for ordered feedback and quoted-input inversion."""
from fractions import Fraction as Q
from math import ceil, floor, isqrt
from pathlib import Path
import json
import sys

from implicit import finite as F, tube as T
from implicit.certify import bern, grid
from overwrite.certify import energy, quiet_metric
from reset.policy import RAMP, STEPS

R, A, MU, NU = T.R0, T.A, T.MU, T.NU
L = Q(".01")
K = 20
DS, DH, DU = Q("1e-6"), Q("1e-5"), Q("2e-6")
MECH = DS+2*(DS+MU*DH+A*DU)/F.LO
TRACK = MECH+K*(DH+L*DS)
SCALE = 10**15


def sat(x):
    if x<0:
        return -sat(-x)
    if x<=Q(".18"):
        return x
    return Q(".2")-max(Q(".22")-x,0)**2/Q(".08")


def rounded(x,sign):
    return Q(sign*ceil(x*SCALE*sign),SCALE)


def advance(box, final=False):
    # State bounds are in (s,w), with w=h-R-L*s.
    bounds = []
    for (s,w),sign in zip(box,(-1,1)):
        assert abs(s)<Q(".201")
        t = Q(0) if final else sat(K*w)
        r = T.field((s+t)/2)[1]
        v = (1-NU)*(w+L*s)+NU*(r-R)-L*t
        error = MECH if final else TRACK
        ds = error+F.LOCAL
        dw = (L+NU*Q("1.443")/2)*error+(1+L)*F.LOCAL
        bounds.append((rounded(t+sign*ds,sign),rounded(v+sign*dw,sign)))
    return bounds


def end_bound(box):
    m=quiet_metric()
    return max(energy(m,s,w+L*s) for s in (box[0][0],box[1][0]) for w in (box[0][1],box[1][1]))

def cells():
    parts=[]
    for i,(k,r,_,_) in enumerate(T.POLY):
        if grid(i+1)<Q("-.57") or grid(i)>Q(".57"):
            continue
        a,b = bern(k),bern(r)
        parts.append((grid(i),grid(i+1),min(a),max(a),min(b),max(b)))
    return parts


PARTS=cells()


def limits(low,high,coef=Q(0)):
    """Bounds for C(x)+r(x)/(1+B)-coef*x and risk, over the whole input interval."""
    assert Q("-.57")<=low<=high<=Q(".57")
    starts,ends,risks=[],[],[]
    for l,h,k1,k2,r1,r2 in PARTS:
        if h<low or l>high:
            continue
        values=[s*(k-coef) for s in (max(l,low),min(h,high)) for k in (k1,k2)]
        starts.append(min(values)+r1/(1+T.B))
        ends.append(max(values)+r2/(1+T.B))
        risks+= [r1,r2]
    return min(starts),max(ends),min(risks),max(risks)


def margin():
    assert RAMP==6
    dt = 2*A
    actuator = Q(".52")
    s_tail = MECH+F.LOCAL
    eps = s_tail+DS
    assert s_tail<Q("1e-5") and eps<Q(".000011")
    hmin,hmax = Q("-.002"),Q(".4")
    mins,maxs = hmin-DH,hmax+DH
    assert Q(".56")+6*eps+DS<Q(".561")<F.S_BOUND and hmax<F.H_BOUND
    assert actuator+DU<F.U_BOUND
    # First six steps: s shrinks by a fixed share. The very last target equals zero.
    _,_,r1,r2 = limits(Q("-.561"),Q(".561"))
    assert (1-NU)*hmin+NU*r1-F.LOCAL>hmin
    h=Q(".364")
    for _ in range(6):
        h=(1-NU)*h+NU*r2+F.LOCAL
        assert h<hmax
    ramp = Q(0)
    for n in range(1,7):
        observed = Q(".56")*n/6+(6-n)*eps+DS
        m=observed*(1-Q(1,2*n))
        lo,hi,_,_ = limits(-m,m,1/((n-Q(1,2))*dt))
        ramp=max(ramp,hi-mins/(1+T.B),maxs/(1+T.B)-lo)
    assert ramp<actuator

    # All subsequent targets are within +/-.2. Including mechanical and local errors,
    # h stays inside [hmin,hmax]. The final step will be checked separately.
    post = Q(".2")+eps
    p,q,r1,r2 = limits(-post,post)
    assert (1-NU)*hmin+NU*r1-F.LOCAL>hmin
    assert (1-NU)*hmax+NU*r2+F.LOCAL<hmax
    # First feedback step: the jump has the same sign as measured w.
    jump=Q(0)
    for sign in (-1,1):
        if sign==1:
            l,u=R-L*eps,maxs
            left,right=-eps,Q(".2")+eps
        else:
            l,u=mins,R+L*eps
            left,right=-Q(".2")-eps,eps
        lo,hi,_,_=limits(left/2,right/2)
        jump=max(jump,right/dt+hi-l/(1+T.B),u/(1+T.B)-lo-left/dt)
    assert jump<actuator
    # Away from rest both consecutive measured w's are on the same plateau.
    threshold=Q(".02")
    dh=NU*max(r2-hmin,hmax-r1)+F.LOCAL
    assert K*(threshold-dh-DH-L*post)>Q(".22")
    flat=eps/dt+max(q-mins/(1+T.B),maxs/(1+T.B)-p)
    assert flat<actuator
    # Near rest, bound the change of target via changes of the measured states.
    change=NU*max(r2-(R-threshold-dh),R+threshold+dh-r1)+F.LOCAL
    movement=K*(change+2*DH+2*L*post)+eps
    active=movement/dt+max(q-(R-threshold-DH)/(1+T.B),(R+threshold+DH)/(1+T.B)-p)
    assert active<actuator
    # Global output shoulder used for non-addressed slots.
    leak=(1+Q("1e-9"))**32-1
    assert Q(".528")*leak+Q("4e-7")<T.NOISE<DU
    assert Q(".528")*(1+leak)<Q(".55")
    return dict(ramp=ramp,jump=jump,plateau=flat,active=active)


def final_command(box):
    ms=max(abs(x[0]) for x in box)+DS
    mh=max(abs(x[1]) for x in box)+L*ms+DH
    p,q,_,_=limits(-ms/2,ms/2)
    bound=ms/(2*A)+max(q-(R-mh)/(1+T.B),(R+mh)/(1+T.B)-p)
    assert bound<Q(".52")
    return bound


def monotonicity():
    # All cells on the working interval have a strictly decreasing risk channel.
    for i,(_,_,_,dr) in enumerate(T.POLY):
        if grid(i+1)<Q("-.201") or grid(i)>Q(".201"):
            continue
        assert min(bern(dr))>=Q("-1.443") and max(bern(dr))<0
    ds=(1-NU)*L-NU*Q("1.443")/2
    dw=1-NU-K*(L+NU*Q("1.443")/2)
    assert min(ds,dw)>0
    return [floor(v*10**12)/10**12 for v in (ds,dw)]


def ordered():
    derivatives=monotonicity()
    inputs=margin()
    assert R+Q(".24")<Q(".364") and R-Q(".124")>Q("-.002")
    box=[(Q('-.00001'),Q('-.002')-R-Q('.000001')),
         (Q('.00001'),Q('.400')-R+Q('.000001'))]
    first=None
    for t in range(RAMP,STEPS):
        val=end_bound(advance(box,True))
        if val<T.REST_S**2 and first is None:
            assert final_command(box)<Q(".52")
            first=t+1
        if t==STEPS-1:
            inputs['finish']=final_command(box)
            box=advance(box,True)
            break
        box=advance(box)
    assert end_bound(box)<Q(".000198")**2
    return dict(command_bounds={k:ceil(v*10**9)/10**9 for k,v in inputs.items()},
                derivative_floors=derivatives,first_sufficient_step=first,steps=STEPS,
                last_box=[[float(y) for y in x] for x in box],
                norm_upper=(isqrt(floor(end_bound(box)*10**24))+1)/10**12)


def lower():
    # One explicitly reachable state after a legal launch, including coordinate errors.
    frame = F.push((Q(0),R,[]),Q("-.5"),Q(0))
    lower=[]
    for i in range(1,50):
        _,h,v=frame
        lower.append((h-Q(sum(abs(y) for x,y in v),T.SCALE),i))
        frame=F.push(frame,noise=Q(0))
    h0,age=max(lower)
    for k,r,_,dr in T.POLY:
        assert min(bern(r))>=Q("-1e-12")
    h=h0
    n=0
    while h>R+T.REST_H:
        n+=1
        h=(1-NU)*h-NU*Q("1e-12")-F.LOCAL
    return dict(launch_age=age,reachable_h_lower=floor(h0*10**10)/10**10,
                necessary_steps=n)


def run():
    from overwrite.certify import phases
    if not __debug__:
        raise RuntimeError("This certificate needs enabled assertions")
    policy=ordered()
    states=phases()
    assert states["min_s"]>=-5600000000 and states["max_s"]<=5600000000
    assert states["min_h"]>=-20000000 and states["max_h"]<=3640000000
    return dict(policy=policy,lower=lower(),phases=states,finite=F.run()["source"])


if __name__=="__main__":
    data=run()
    path=Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        path.write_text(json.dumps(data,indent=2)+"\n")
    else:
        assert json.loads(path.read_text())==data
    print(json.dumps(data,sort_keys=True))
