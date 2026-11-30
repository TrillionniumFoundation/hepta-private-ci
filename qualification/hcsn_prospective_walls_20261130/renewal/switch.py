"""Exact active/refractory laws at a switch, followed by an independently priced window."""
import math
import numpy as np
import torch
from renewal import positive_first_passage

D=torch.float64
def T(v):return torch.as_tensor(v,dtype=D)
NODES,WEIGHTS=(T(x) for x in np.polynomial.legendre.leggauss(96))
S=.50;RESET=.20;REF=.15


def quad_segment(fn,lo,hi=None):
    lo=T(lo);z=(NODES+1)/2;w=WEIGHTS/2
    if hi is None:
        x=lo+z/(1-z);jac=1/(1-z).square()
    else:
        hi=T(hi);x=lo+(hi-lo)*z;jac=hi-lo
    return (w*jac*fn(x)).sum()


def count(t,x,c):
    t,x,c=torch.broadcast_tensors(T(t),T(x),T(c))
    # Dataset windows in this module have a registered upper endpoint of 1.45.
    if torch.any(t>1.45+1e-12):raise ValueError('unsupported observation horizon')
    offsets=torch.arange(10,dtype=D)
    time=t[...,None]-REF*offsets;z=x[...,None]+RESET*offsets
    safe=torch.where(time>0,time,1.)
    return torch.where(time>0,positive_first_passage(safe,z,c[...,None],T(S)),0.).sum(-1)


def flux_density(t,z,c):
    safe=torch.where(t>0,t,1.)
    f=z/(S*torch.sqrt(2*torch.pi*safe**3))*torch.exp(-(z-c*safe).square()/(2*S*S*safe))
    return torch.where(t>0,f,0.)


def age_law(age,first_time,initial,c):
    n=torch.arange(10,dtype=D);t=first_time-age[:,None]-REF*n
    return flux_density(t,initial+RESET*n,c).sum(-1)


def folded_heat(t,z,d,y,c):
    # Convolution of hitting distance z and the killed transition from d.
    val=z+torch.abs(y-d);reflection=z+d+y
    log_prefactor=c*(z+d-y)/(S*S)-c*c*t/(2*S*S)-.5*math.log(2*math.pi*S*S*t)
    log_primary=log_prefactor-val.square()/(2*S*S*t)
    gap=(val-reflection)*(val+reflection)/(2*S*S*t)
    return torch.exp(log_primary)*(-torch.expm1(gap))


def active_law(y,first_time,initial,c):
    q=folded_heat(first_time,0.,initial,y,c)
    n=1
    while first_time-n*REF>1e-12:
        q=q+folded_heat(first_time-n*REF,initial+(n-1)*RESET,RESET,y,c)
        n+=1
    return q


def drift_at_contract(log_shift,quotes):
    wall=quotes['base_wall']*torch.exp(T(log_shift))
    a=T(quotes['low']);b=T(quotes['high'])
    mix=(wall-a[0])/(b[0]-a[0]);e,p=(a[1:]+mix[...,None]*(b[1:]-a[1:])).unbind(-1)
    return .30+.60*(torch.tanh(p/20)-torch.tanh(e/20))


def compose(first_time,second_time,initial,c0,c1,jump):
    # All validated examples have scalar known clock; the two searched parameters
    # are the new log-wall and second-window drift. Respect the cusp at reset.
    if not 0<first_time<=1.45 or not 0<second_time<=1.45:raise ValueError('unsupported interval')
    c0,c1,jump=T(c0),T(c1),T(jump)
    borders=[T(0.),T(RESET),T(initial)]
    if jump.item()>0:borders.append(jump)
    borders=sorted(borders,key=lambda u:u.item())
    unique=[borders[0]]
    for b in borders[1:]:
        if b.item()>unique[-1].item():unique.append(b)
    first=count(first_time,initial,c0);immediate=T(0.);survivor_next=T(0.);live=T(0.)
    intervals=list(zip(unique,unique[1:]))+[(unique[-1],None)]
    crossing_next=1+count(second_time-REF,RESET,c1)
    for lo,hi in intervals:
        mass=quad_segment(lambda y:active_law(y,first_time,initial,c0),lo,hi);live=live+mass
        if hi is not None and hi.item()<=jump.item():
            immediate=immediate+mass;survivor_next=survivor_next+mass*crossing_next
        else:
            survivor_next=survivor_next+quad_segment(lambda y:active_law(y,first_time,initial,c0)*count(second_time,y-jump,c1),lo,hi)
    ceiling=min(first_time,REF)
    ref=quad_segment(lambda a:age_law(a,first_time,initial,c0),0.,ceiling)
    nextref=quad_segment(lambda a:age_law(a,first_time,initial,c0)*count(second_time-REF+a,RESET,c1),0.,ceiling)
    return dict(first=first,live=live,refractory=ref,instant=immediate,second=survivor_next+nextref,total=first+survivor_next+nextref)
