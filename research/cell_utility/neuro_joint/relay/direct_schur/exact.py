"""Dyadic projected sufficient statistics and exact local audit of installed coefficients."""
from fractions import Fraction as F
from math import frexp
from struct import Struct

import numpy as np

from ..direct_shards.wire import N
from ..model import check


P = 17
REPLY = Struct("<h17bff")


def projected(source,v):
    w = np.zeros(N)
    w[65:] = v
    t,exponent = source.residual(w,False)
    unit = 1<<exponent
    c = [0]*P
    for value,row in zip(t,source.a,strict=True):
        for j,_ in row:
            if j<P:
                # Only nonzero binary entries occur in this part.
                c[j] += value
    cross = [F(a,unit) for a in c]
    label = F(sum(a*b for a,b in zip(t,source.labels,strict=True)),unit)
    square = F(sum(a*a for a in t),unit*unit)
    return cross+[label,square]


def power(e):
    return F(1<<e) if e>=0 else F(1,1<<(-e))


def encode(values):
    c,d,e = values[:P],values[P],values[P+1]
    check(len(values)==P+2 and e>=0,"projected terms")
    peak = max(map(abs,c))
    scale = max(-149,frexp(float(peak))[1]-7) if peak else -149
    scale += int(peak>127*power(scale))
    check(-149<=scale<=127,"scale")
    step = power(scale)
    q = [round(v/step) for v in c]
    check(max(map(abs,q))<=127,"cross terms")
    return REPLY.pack(scale,*q,float(d),float(e))


def scalar(value):
    center = np.float32(value)
    check(np.isfinite(center),"center")
    lo,hi = [np.nextafter(center,np.float32(s)) for s in (-np.inf,np.inf)]
    check(np.isfinite(lo) and np.isfinite(hi),"finite support")
    center = F(float(center))
    return center,max(center-F(float(lo)),F(float(hi))-center)


def decode(raw):
    check(len(raw)==REPLY.size,"projection length")
    scale,*q,d,e = REPLY.unpack(raw)
    check(-149<=scale<=127 and min(q)>=-127 and e>=0,"projection fields")
    step = power(scale)
    center,radius = zip(scalar(d),scalar(e),strict=True)
    return [step*k for k in q]+list(center),[step/2]*P+list(radius)


def aggregate(terms):
    return [sum(v) for v in zip(*terms,strict=True)]


def exact_parameters(values):
    binary = [float(x).as_integer_ratio() for x in values]
    scale = max(d for _,d in binary)
    return [n*(scale//d) for n,d in binary],scale


def loss(sources,w):
    # Direct independent sparse row evaluation, including the ridge term.
    codes,scale = exact_parameters(w)
    answer = F(4*sum(v*v for v in codes),scale*scale)
    for source in sources:
        unit = scale<<source.exponent
        local = 0
        for row,label in zip(source.a,source.labels,strict=True):
            r = sum(n*codes[j] for j,n in row)-label*unit
            local += r*r
        answer += F(local,unit*unit)
    return answer


def norm(v):
    codes,scale = exact_parameters(v)
    return F(sum(n*n for n in codes),scale*scale)


def history_change(b,q,base,next_beta):
    u,v = ([F(float(x)) for x in coeff] for coeff in (base,next_beta))
    combined = [x+y for x,y in zip(u,v,strict=True)]
    return sum((after-before)*(sum(k*n for n,k in zip(row,combined,strict=True))-2*t)
               for after,before,row,t in zip(v,u,b.tolist(),q.tolist(),strict=True))


def interval(b,q,v2,base,beta,alpha,center,radius):
    a = F(float(alpha))
    constant = history_change(b,q,base,beta)+4*(a*a-1)*v2
    linear = [2*(a*F(float(x))-F(float(y))) for x,y in zip(beta,base,strict=True)]
    linear.extend([-2*(a-1),a*a-1])
    change = constant+sum(k*c for k,c in zip(linear,center,strict=True))
    slack = sum(abs(k)*r for k,r in zip(linear,radius,strict=True))
    return change-slack,change+slack
