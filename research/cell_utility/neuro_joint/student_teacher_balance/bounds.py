"""Directed arithmetic for either lattice. Charges use the published ratio protocol."""
from fractions import Fraction as Q
from hashlib import sha256
import struct

from ..student_teacher_ratio import power as p

check=p.check
R,M,T,E=p.R,p.M,p.T,p.E
L=10**45
STEPS={1024:4095,16384:32767}


def powers(scores,step):
    check(step in STEPS and len(scores)==64 and max(map(abs,scores))<=STEPS[step])
    out={0:(L,L)}
    for sign,a,b in ((1,step+1,step),(-1,step,step+1)):
        low=high=L
        for i in range(1,max(sign*x for x in scores)+1):
            low,high=(low*a)//b,-((-high*a)//b)
            out[sign*i]=(low,high)
    check(max(hi-lo for lo,hi in out.values())<10**8)
    return [out[x] for x in scores]


def values(states,scores,step):
    rows=powers(scores,step)
    width=max(v for u,v in rows)-min(u for u,v in rows)
    extra=2*E*width
    result=[]
    for group in (False,True):
        upper=max(sum(v*w for (u,v),w in zip(rows,row,strict=True)) for event,row in states.values() if event==group)
        result.append(p.ceil((Q(upper,T*T)+extra)*M/L))
    return result


def header(states,scores,step):
    u=values(states,scores,step)
    v=values(states,[-x for x in scores],step)
    check(u[0]<u[1] and v[0]>v[1])
    return dict(upper=u,inverse=v,score=scores,step=step)


def expansion(model):
    u=p.point(model["upper"],Q(3,4))
    v=p.point(model["inverse"],Q(19,20))
    return u,v


def logarithm(step):
    return p.ln(Q(step+1,step))


def necessary(step,rho):
    return p.round_up(p.combine(p.times(-1,p.INV_ALPHA),p.times(-1,p.INV_BETA),logarithm(step)),
                      p.times(2,p.ln(Q(rho,R))))


def cutoff(n,u,step):
    return p.round_up(p.combine(p.times(n,p.ln(u)),p.INV_ALPHA),logarithm(step))


def exponent(n,moment,point,miss,step):
    return p.combine(p.times(n,p.ln(moment)),p.times(point-1 if miss else -point,logarithm(step)))


def inspect(n,model):
    step=model["step"]
    u,v=expansion(model)
    c=cutoff(n,u,step)
    false=exponent(n,u,c,False,step)
    check(p.combine(false,p.INV_ALPHA)[1]<=0<p.combine(false,p.INV_ALPHA,logarithm(step))[0])
    miss=exponent(n,v,c,True,step)
    result=p.combine(miss,p.INV_BETA)
    check(result[0]>0 or result[1]<=0)
    return [c,p.probability(false[1]),p.probability(miss[1]),result[1]<=0]


def audit(model,rho):
    u,v=expansion(model)
    check(u*v>=Q(rho,R)**2)
    step=model["step"]
    prior=necessary(step,rho)
    digest=sha256()
    rows=[]
    first=None
    count=0
    for n in range(1,16385):
        answer=inspect(n,model)
        rows.append(answer)
        digest.update(struct.pack("<iqq?",*answer))
        if answer[-1]:
            if first is None:
                first=n
            count+=1
    check(first is not None and first>=prior)
    keep=sorted({*p.a.HISTORIES,prior,first-1,first,first+1,1653})
    return dict(needed=prior,first=first,digest=digest.hexdigest(),passed=count,
                rows={n:rows[n-1] for n in keep})
