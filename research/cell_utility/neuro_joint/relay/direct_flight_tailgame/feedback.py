"""Fair synthetic responses, no direct replacement of physical income."""
from fractions import Fraction as F
from math import comb
from ..direct_flight.simulator import check
from ..direct_flight_uniform.solve import mix
from ..direct_flight_uniform.tree import project
from ..direct_flight_obscured.tree import alternatives
from ..direct_flight_jointfloor.game import rates
from ..direct_flight_jointfloor.policy import sequence


def marginal(code,h):
    # Conditional on j open opportunities, only the synthetic replies vary.
    states = {0:F(1)}
    estimates = []
    for _ in range(h):
        estimates.append(sum((w for i,w in states.items() if code>>i&1),F(0)))
        after = {}
        for i,w in states.items():
            if code>>i&1:
                after[3*i+2] = after[3*i+3] = w/2
            else:
                after[3*i+1] = w
        check(sum(after.values())==1,"synthetic feedback")
        states = after
    return tuple(estimates)


def blind_equivalent(codes,weights,h):
    q = tuple(sum(x*w for x,w in zip(col,weights,strict=True)) for col in
              zip(*(marginal(c,h) for c in codes),strict=True))
    check(q[:2]==(F(1,3),F(1)),"offer prefix")
    cuts = sorted({F(0),F(1),*q})
    policies = []
    mixture = []
    for a,b in zip(cuts,cuts[1:]):
        schedule = sum(int(x>=b)<<i for i,x in enumerate(q))
        policies.append(sequence(schedule,h))
        mixture.append(b-a)
    return q,tuple(policies),tuple(mixture)


def direct(profile,q):
    n,m,k,total,_ = profile
    p = [sum(comb(i,j)*q[j] for j in range(i+1))/2**(i+1) for i in range(k)]
    gain = []
    for law in alternatives(k):
        gain.append(sum(v*(F(total*(1+z),2*k)-11) for v,z in zip(p,law,strict=True)))
    return project(gain,n,k),sum(p,F(0))


def diagnostics(profile,actual,synthetic,q):
    a,b,c = actual
    x,y,z = synthetic
    base,ref,_ = rates(profile)
    check(all(h+i==j+k for h,i,j,k in zip(a,b,x,y,strict=True)),"oracle")
    fake,count = direct(profile,q)
    check(y==fake and min(z)==max(z)==count,"equivalent blind acquisition")
    return dict(real_joint=min(base+min(b),ref-max(a)),synthetic_joint=min(base+min(y),ref-max(x)),
                real_attempts=c,synthetic_attempts=count,real_min_full=base+min(b),
                synthetic_min_full=base+min(y),real_regret=max(a),synthetic_regret=max(x),
                real_net=b,synthetic_net=y,more=sum(v>count for v in c),
                equal=sum(v==count for v in c),fewer=sum(v<count for v in c))
