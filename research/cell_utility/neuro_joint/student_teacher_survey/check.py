"""Audit both threshold tests and solve the nested probability problem directly."""
from fractions import Fraction as Q
from hashlib import sha256
from math import isqrt
from pathlib import Path
import json

from . import verify as v

HERE,R,OFF=v.HERE,10**12,1<<60
check,read=v.check,v.read


def ceiling(x):
    return -((-x)//1)


def groups(spec):
    bound=[]
    for index in ("0","1"):
        row=spec["groups"][index]
        bound.append([Q(Q(row[k])*R//1,R) if k=="minimum" else Q(ceiling(Q(row[k])*R),R)
                      for k in ("minimum","maximum","second")])
    return bound


def sigma(n,limits):
    width=limits[1]-limits[0]
    value=7*n*width**2
    check(value%2==0)
    return isqrt(value//2-1)+1


def distribution(g,p):
    a,b,z=[before+(after-before)*p for before,after in zip(*g,strict=True)]
    nearest=a if a>0 else b if b<0 else Q(0)
    return a,b,z-nearest**2


def masses(n,point,limits,bounds):
    top=n*limits[-1]
    if point>top:
        return [Q(0),Q(0)]
    a,b,var=bounds
    left=n*a+1-point
    right=point-n*b
    v=n*var
    def tail(t):
        if t<=0:
            return Q(1)
        high=v/(v+t*t)
        if 2*t*t>=7*n*(limits[1]-limits[0])**2:
            high=min(high,Q(1,1024))
        return high
    return [1-tail(left),tail(right)]


def lower(use,high,s,t):
    # Minimize (x-y)s+yt with x in use, y in high and y<=x.
    # Fix y first. The optimal x is a boundary or max(y,use.low).
    a,b=use
    c,d=high
    check(c<=a and d<=b)
    if s<=0:
        return b*s+min(c*(t-s),d*(t-s))
    return min(max(a,y)*s+(t-s)*y for y in (c,d,max(c,min(a,d))))


def audit_case(n,k,delta,raw,limits,stats,rates,cash,prices,scenario):
    edge=sigma(n,limits)
    thresholds=[]
    for fee,name,amount in zip((75,90),prices,cash,strict=True):
        value=Q(fee+delta,100)
        on=value<=1 and name>rates/(k*64)
        z=None
        if on:
            hi=distribution(stats,value)[1]
            z=ceiling(hi*n+edge)
            on=z<=n*limits[-1]
        thresholds.append(z if on else OFF)
        if on:
            check(amount==((name-rates/(64*k))*R)//1)
        else:
            check(amount is None)
    check(thresholds==raw["cuts"])
    count=0
    for p,row in zip((0,50,75,80,90,95,100),raw["power"],strict=True):
        bounds=distribution(stats,Q(p,100))
        any_=masses(n,min(thresholds),limits,bounds)
        strong=masses(n,thresholds[1],limits,bounds)
        for index,(left,right) in enumerate((any_,strong)):
            check(row[2*index]==(left*R)//1 and row[2*index+1]==ceiling(right*R))
        fraction=max(Q(0),Q(p-delta,100))
        lo,hi=[(z[0]+z[1]*fraction)/Q(64*10**30) for z in scenario]
        if thresholds[0]==OFF:
            worst=min(any_[0]*hi,any_[1]*hi)
        else:
            worst=lower(any_,strong,lo,hi)
        check(row[-1]==((worst-rates/(64*k))*R)//1)
        count+=int(row[-1]>0)
    return count


def run():
    path=(HERE/"gate.json").read_bytes()
    record=json.loads(path)
    check(record["off"]==OFF and record["grid"]==R and record["at"]==[0,50,75,80,90,95,100])
    check(all(sha256((HERE/x).read_bytes()).hexdigest()==y for x,y in record["files"].items()))
    proof=read("verified")
    policy=read("../student_teacher_slope/selection")["results"]["main"]["winning"]
    scenario=[policy[k] for k in ("T-454@6","T-286")]
    prices=[Q(((100*x[0]+p*x[1])*10**18)//(100*64*10**30),10**18)
            for x,p in zip(scenario,(75,90),strict=True)]
    cpu=Q(read("../student_teacher_pilot/price")["tree"])
    summary={}
    for label,size in (("positive",24),("calibrated",304)):
        scheme=record["records"][label]
        check(scheme["bytes"]==size)
        limits=proof[label]["limits"]
        stats=groups(proof[label])
        total=ready=wins=0
        for n in (16,64,256,1024,4096):
            history=scheme["prices"][str(n)]
            wire=size+Q(290*n,48)
            clock=2*n*cpu+Q(64*n,10**6)
            cost=wire/100000+clock/10
            check((wire,clock,cost)==tuple(Q(history[k]) for k in ("wire","cpu","fee")))
            check(history["penalty"]==sigma(n,limits))
            for rate,tag in zip(prices,("75","90"),strict=True):
                length=history["required_periods"][tag]
                check(length%64==0 and 64*(length-64)*rate<=cost<64*length*rate)
            for k in (64,256,1024,4096,16384):
                for shift in (0,2,5,10,25):
                    row=history["application"][str(k)][str(shift)]
                    wins+=audit_case(n,k,shift,row,limits,stats,cost,row["net"],prices,scenario)
                    total+=7
                    ready+=int(min(row["cuts"])!=OFF)
        summary[label]=dict(cases=total,positive=wins,collect=ready)
    return dict(source=sha256(path).hexdigest(),results=summary)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
