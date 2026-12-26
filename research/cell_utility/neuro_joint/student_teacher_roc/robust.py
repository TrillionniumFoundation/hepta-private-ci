"""Single-stage robust overlap. Two feasible endpoint masks plus an explicit dual certificate."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import train as t

check,d,a,HERE=t.check,t.d,t.a,t.HERE
LEVEL=Q(1,20)
SCALE=1<<80
GRID=10**12
FILES=("DEPENDENCE.md","selection.json","robust.py","test_robust.py",
       "../student_teacher_decide/selection.json","../student_teacher_decide/power.py")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def floor(value):
    return value.numerator*GRID//value.denominator


def interval(x,y):
    check(x<=y)
    return [floor(x),-floor(-y)]


def dual(h,i,s,total,pivot,weight,epsilon):
    left=weight.numerator
    right=weight.denominator-left
    denominator=left*i[pivot]+right*s[pivot]
    check(0<=weight<=1 and denominator>0)
    x=63*max(0,h[pivot]*left-denominator)
    y=63*h[pivot]*right
    slack=sum(max(0,63*denominator*(u-v)-x*v-y*w)
              for u,v,w in zip(h,i,s,strict=True))
    bound=126*epsilon+(LEVEL+epsilon)*Q(x+y,denominator)+max(Q(0),Q(slack,total*denominator)-1)
    return bound,(x,y,denominator)


def proposal(h,i,s,weight,cap):
    mixed=[weight.numerator*first+(weight.denominator-weight.numerator)*second
           for first,second in zip(i,s,strict=True)]
    target=weight.denominator*cap
    used=0
    codes=[0]*len(h)
    for key in t.c.order(h,mixed):
        cost=mixed[key]
        if used+cost>target:
            codes[key]=((target-used)*SCALE)//cost
            check(0<=codes[key]<SCALE)
            return codes,key
        codes[key]=SCALE
        used+=cost
    raise ArithmeticError("all retained")


def mix(h,i,s,interval_,cap):
    first,j=proposal(h,i,s,interval_[0],cap)
    second,k=proposal(h,i,s,interval_[1],cap)
    def dot(a,b):
        return sum(v*w for v,w in zip(a,b,strict=True))
    dif1=dot(first,i)-dot(first,s)
    dif2=dot(second,i)-dot(second,s)
    check(dif1>=0>=dif2 and dif1>dif2)
    p=(-dif2*SCALE)//(dif1-dif2)
    codes=[p*l+(SCALE-p)*r for l,r in zip(first,second,strict=True)]
    most=max(dot(codes,i),dot(codes,s))
    q=min(SCALE,(cap*SCALE**3)//most)
    weights=[q*v for v in codes]
    check(max(weights)<=q*SCALE**2 and min(weights)>=0)
    check(max(dot(weights,i),dot(weights,s))<=cap*SCALE**3)
    return weights,q,dict(first=j,second=k,first_probability=first[j],second_probability=second[k],
                          blend=p,test=q,mix=list(map(str,interval_)))


def performance(values,test,rows):
    check(test*SCALE**2>=max(values)>=0 and min(values)>=0 and test<=SCALE)
    rates=[Q(sum(v*m for v,m in zip(values,row,strict=True)),a.TOTAL*SCALE**3) for row in rows]
    check(max(rates[2:])+a.EPS<=LEVEL)
    score=63*(rates[0]-rates[2])-Q(test,SCALE)
    margin=126*a.EPS
    return dict(score=interval(score-margin,score+margin),
                rates={k:interval(max(Q(0),v-a.EPS),min(Q(1),v+a.EPS)) for k,v in zip(a.KINDS,rates,strict=True)})


def run(data):
    files=identity()
    rows=d.load(data)
    h,o,i,s=rows
    previous=json.loads((d.HERE/"selection.json").read_bytes())
    check(previous["files"]==d.identity())
    known=previous["levels"]["5"]
    limits=known["limits"]["hidden"]
    table=known["tables"]["hidden"]
    rate=Q(limits["weight"])
    threshold=limits["pivot"]
    top,prices=dual(h,i,s,a.TOTAL,threshold,rate,a.EPS)
    check(min(prices)>0)
    cap=int((LEVEL-a.EPS)*a.TOTAL)
    probability,q,meta=mix(h,i,s,list(map(Q,limits["interval"])),cap)
    random=performance(probability,q,rows)
    old=performance([SCALE**3*int(v) for v in d.read(bytes.fromhex(table["bits"]))],SCALE,rows)
    check(old["score"][0]<=random["score"][0]<=top*GRID)
    check(files==identity())
    return dict(files=files,upper=-floor(-top),gap=-floor(-top)-random["score"][0],multipliers=[
        interval(Q(v,prices[2]),Q(v,prices[2])) for v in prices[:2]],pivot=threshold,weight=str(rate),
        grid=GRID,coin=SCALE,randomized=random,construction=meta,deterministic=old)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).read_bytes()),sort_keys=True,indent=2))
