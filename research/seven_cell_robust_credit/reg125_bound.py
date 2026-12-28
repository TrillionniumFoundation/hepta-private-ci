"""Exact finite-horizon weighted-majority mistake certificate. It applies only to the L stream."""
from fractions import Fraction
import sys
from lineage_source import check,wire
from reg125_update import UNIT,RATES


def permits(n,d,best,mistakes):
    # Compare q**best to n * alpha**mistakes by exact integer comparison.
    return ((d-1)**best * (2*UNIT*d)**mistakes <=
            n * d**best * (2*UNIT*d-UNIT+n)**mistakes)


def ceiling(n,d,best,steps):
    check(0<=best<=steps<=1088 and n in (3,8) and d in RATES)
    low,high=0,steps+1
    while high-low>1:
        mid=(low+high)//2
        if permits(n,d,best,mid):
            low=mid
        else:
            high=mid
    check(permits(n,d,best,low))
    if low<steps:
        check(not permits(n,d,best,low+1))
    return low


def bound(models):
    steps=sum(o["steps"] for o in models)
    m,h=models[-1]["models"]["carry"]["counts"]
    mistakes=sum(o["models"]["carry"]["loss"] for o in models)
    check(0<=min(m+h) and max(m+h+[mistakes])<=steps)
    first=[ceiling(8,d,min(m),steps) for d in RATES]
    second=ceiling(3,8,min(h),steps)
    nested=ceiling(3,8,min(first),steps)
    check(all(k<=lim for k,lim in zip(h,first,strict=True)) and mistakes<=second<=nested)
    return dict(steps=steps,expert_errors=m,speed_errors=h,mistakes=mistakes,
                speed_limits=first,outer_limit=second,composed_limit=nested)


def run():
    checked=0
    table=[]
    for n,ds in ((8,RATES),(3,[8])):
        for d in ds:
            q=Fraction(d-1,d)
            a=1-(Fraction(1,2)-Fraction(n,2*UNIT))/d
            for best in range(65):
                last=max(i for i in range(65) if q**best<=n*a**i)
                check(ceiling(n,d,best,64)==last)
                checked+=1
            table.append([n,d,*[ceiling(n,d,m,1088) for m in (0,1,10,50,100,200,500)]])
    return dict(exact=checked,table=table)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
