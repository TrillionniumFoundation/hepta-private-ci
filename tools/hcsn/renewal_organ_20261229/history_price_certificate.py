"""Exact direct writes under one aggregate price equation and sequential coordinate probes."""
from fractions import Fraction as F
from itertools import product
from math import isqrt
from pathlib import Path
import json

Q=1<<24


def need(v):
    if not v:
        raise ValueError('certificate')


def rnd(x):
    return (x+F(1,2))//1


def score(w):
    x,y,z=w
    return 2*x+10*y+z


def cost(w,u):
    a,b,c=[x-y for x,y in zip(w,u)]
    return 9*a*a+12*b*b+4*c*c+2*(b-c)**2


def write(prior,target,fixed=None):
    # Eliminate z. Solve both exact stationarity equations via the Hessian.
    def point(x,y):
        return (x,y,target-2*x-10*y)
    def g(x,y):
        return cost(point(x,y),prior)
    g0=g(0,0)
    u=g(1,0)+g(-1,0)-2*g0
    v=g(0,1)+g(0,-1)-2*g0
    t=g(1,1)-g(1,0)-g(0,1)+g0
    d=(g(-1,0)-g(1,0))*F(1,2)
    e=(g(0,-1)-g(0,1))*F(1,2)
    need(u>0 and v>0 and u*v-t*t>0)
    x=(d*v-e*t)/(u*v-t*t) if fixed is None else F(fixed)
    y=(e-t*x)/v
    candidate=point(rnd(x),rnd(y))
    need(min(candidate)>=0)
    gap=cost(candidate,prior)-g(x,y)
    # Cost increment from optimum is at least four times squared coordinate change.
    h=isqrt(gap//4)+2
    def values(c):
        return range(c//1-h,c//1+h+1)
    choices=product(values(x) if fixed is None else [fixed],values(y))
    z=min((g(a,b),point(a,b)) for a,b in choices if min(point(a,b))>=0)
    need(score(z[1])==target and min(z[1])>=0 and z[0]<=Q*Q)
    return dict(weights=z[1],four_times_metric=z[0],radius=h,center=point(x,y))


def lift(stage,probes,target,extra):
    scale=1<<extra
    # Downconvert coordinates to Q24 by nearest integer with positive ties up.
    ref=tuple(scale*x for x in stage)
    options=[]
    for a in product(*(range(x*scale-scale//2,x*scale+scale//2+1) for x in probes)):
        if tuple(rnd(F(x,scale)) for x in a)!=probes:
            continue
        if score(a)!=target*scale:
            continue
        options.append((cost(a,ref),a))
    if not options:
        return dict(count=0)
    value,w=min(options)
    need(value<=(scale*Q)**2)
    return dict(count=len(options),weights=w,scaled_cost=value)


def run():
    base=json.loads(Path(__file__).with_name('history_price.json').read_bytes())
    prior=tuple(rnd(Q*F(x)) for x in base['from'][1:])
    target=base['target']
    authored=(F(6,100),F(3,1000),F(8,100))
    need(score(authored)==F(23,100))
    probes=tuple(rnd(Q*x) for x in authored)
    first=write(prior,target)
    second=write(first['weights'],target,probes[0])
    naive_second=(probes[0],*first['weights'][1:])
    need(score(naive_second)!=target)
    ext=[lift(second['weights'],probes,target,k) for k in range(3)]
    need(not ext[0]['count'] and not ext[1]['count'] and ext[2]['count'])
    need(score(base['rounded'][1:])-target==base['rounded_excess']==-4)
    need(score(probes)-target==3)
    need(first['weights'][0]!=second['weights'][0])
    return dict(prior=prior,target=target,probes=probes,
                first=first['weights'],second=second['weights'],
                naive_second_error=score(naive_second)-target,
                original_rounded_error=base['rounded_excess'],
                independent_probe_error=score(probes)-target,
                first_radius=first['radius'],second_radius=second['radius'],lifts=ext)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True))
