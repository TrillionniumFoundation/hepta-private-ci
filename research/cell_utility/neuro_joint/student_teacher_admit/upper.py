"""Charge a false opening once, with explicit domains before and after the opening coin."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..student_teacher_watch import bound as b

HERE=Path(__file__).parent
S,N,M,c,t,eps,check=b.S,b.N,b.M,b.c,b.t,b.EPS,b.check
B=c.FOCUS
ALPHA=Q(1,20)
BEFORE,AFTER="before","after"
TRIALS=(0,1,2,4,8,16,32,64,128,256,512)
FILES=("PLAN.md","__init__.py","upper.py","test_upper.py","../student_teacher_watch/bound.py",
       "../student_teacher_watch/bound.json","../student_teacher_watch/selection.json",
       "../student_teacher_likelihood/grid.py","../student_teacher_likelihood/dynamic.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def frame(h,i,base,epsilon=eps):
    model=b.split(h,i,base)
    points=model["points"]
    cap=Q(B)+N*N*epsilon
    low=lambda v:(v.numerator*S)//v.denominator
    prices=[low(z) for z in points]
    lower=[low(z*cap) for z in points]
    upper=[t.g.ceil(S*z*cap) for z in points+[model["cut"]]]
    current=[0]*len(prices)
    tables={BEFORE:[],AFTER:[]}
    for n in range(1,N+1):
        free=[max(0,S-pay+child) for pay,child in zip(prices,b.average(model,current),strict=True)]
        current=b.dual(free,lower,upper)
        check(min(current)>=0 and max(current)<=n*S)
        if n>=N-M:
            tables[BEFORE].append(free)
            tables[AFTER].append(current)
    return dict(model=model,tables=tables,charges=prices,error=epsilon)


def charge(data,condition,penalty):
    # Using floor(z*S) to value a nonnegative cost can only raise an upper bound.
    check(penalty>=0 and condition in (BEFORE,AFTER))
    fees=data["charges"]
    penalty=Q(penalty)
    extra=[pay*penalty.numerator//penalty.denominator for pay in fees]
    optimum=None
    for enabled in data["tables"][condition]:
        wait=b.average(data["model"],optimum) if optimum is not None else [0]*len(fees)
        optimum=[max(0,value-added,child-normal)
                 for value,added,child,normal in zip(enabled,extra,wait,fees,strict=True)]
    root=1+2*data["model"]["k"]
    check(data["model"]["points"][root]==1)
    return Q(optimum[root],S)+2*N*N*data["error"]+penalty*(ALPHA+M*data["error"])


def bracket(values):
    j=min(range(len(values)),key=lambda i:(values[i],i))
    return Q(TRIALS[max(0,j-1)]),Q(TRIALS[min(len(values)-1,j+1)])


def refine(fn,left,right):
    tested={}
    def score(point):
        if point not in tested:
            tested[point]=fn(point)
        return tested[point]
    score(left)
    score(right)
    for _ in range(12):
        low=(2*left+right)/3
        high=(left+2*right)/3
        if score(low)<=score(high):
            right=high
        else:
            left=low
    score(left)
    score(right)
    return tested


def run(raw):
    files=identity()
    started=t.start()
    reference=json.loads((c.HERE/"bound.json").read_bytes())
    selection=json.loads((c.HERE/"selection.json").read_bytes())
    check(reference["files"]==b.identity() and selection["files"]==c.identity())
    feasible=selection["intervals"]["1"]["budgets"][str(B)]["watch"]["resource"][0]
    simple=reference["best"][str(B)]["1"]
    h,_,i,_=t.previous.load(raw)
    clocks={}
    source={}
    for base in (32,64):
        mark=t.start()
        source[base]=frame(h,i,base)
        clocks[str(base)]=t.elapsed(mark)
    reports={}
    for condition in (BEFORE,AFTER):
        mark=t.start()
        initial=[charge(source[32],condition,p) for p in TRIALS]
        left,right=bracket(initial)
        tests=refine(lambda p:charge(source[64],condition,p),left,right)
        tests[Q(0)]=charge(source[64],condition,0)
        if condition==AFTER:
            check(t.hi(tests[Q(0)])==simple)
        all_rows=[(v,Q(p),32) for v,p in zip(initial,TRIALS,strict=True)]+[(v,p,64) for p,v in tests.items()]
        v,price,base=min(all_rows)
        bound=min(simple,t.hi(v))
        check(feasible<=bound)
        reports[condition]=dict(upper=bound,price=str(price),base=base,improved=t.hi(v)<simple,
                                gap=bound-feasible,bracket=[str(left),str(right)],
                                rough=[[p,t.hi(w)] for p,w in zip(TRIALS,initial,strict=True)],
                                fine=[[str(p),t.hi(w)] for p,w in sorted(tests.items())])
        clocks[condition]=t.elapsed(mark)
    clocks["full"]=t.elapsed(started)
    check(files==identity())
    return dict(files=files,old=simple,lower=feasible,grid=t.GRID,cap=B,conditions=reports),clocks


if __name__=="__main__":
    results,timing=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(timing,indent=2,sort_keys=True),file=stream)
    print(json.dumps(results,indent=2,sort_keys=True))
