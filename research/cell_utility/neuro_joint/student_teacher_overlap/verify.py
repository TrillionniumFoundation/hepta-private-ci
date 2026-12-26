"""Check fixed-pair necessity and constructive sufficiency using a packed GMP power."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from . import power as b
from ..student_teacher_separate import audit as a

Q,check,HERE,S=b.Q,b.check,b.HERE,b.S
A=Q(1,1024)
B=Q(1,20)
UNIT=10**15


def tick():
    return time.process_time_ns(),time.monotonic_ns()


def elapsed(start):
    cpu,wall=tick()
    return dict(cpu=cpu-start[0],wall=wall-start[1])


def load(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def original(raw,packet):
    _,totals,_,_=a.old.read(raw,packet)
    _,bins=a.project(a.read("fit"),totals)
    laws=a.populations(bins)
    fixed=load("../student_teacher_ratio/fit")
    names=fixed["labels"]
    check(len(names)==len(set(names))==12 and set(names)==set(laws))
    result=[]
    for p,coeff in zip((75,95),fixed["choices"],strict=True):
        den=100*a.D
        mass=[]
        for key,count in zip(names,coeff,strict=True):
            check(count>=0)
            good,counts=laws[key]
            mass.append(count*(p if good else 100-p))
        check(sum(mass)==den and sum(v for v,key in zip(mass,names,strict=True) if laws[key][0])==p*a.D)
        cells=[sum(v*laws[key][1][i] for key,v in zip(names,mass,strict=True)) for i in range(64)]
        check(min(cells)>0 and sum(cells)==den*a.T*a.T)
        result.append(cells)
    check(fixed["affinity"][0]==a.affinity(*result)==996994491748799)
    return result


def expand(counts,grid,labels,split):
    x,y=counts
    total=sum(x)
    check(total==sum(y))
    p,q=defaultdict(Q),defaultdict(Q)
    r=Q(grid+1,grid)
    for i,j,k in zip(x,y,labels,strict=True):
        if split:
            u,v=r**k,r**(k+1)
            check(u*i<=j<v*i)
            low,high=(v*i-j)/(v-u),(j-u*i)/(v-u)
            check(low>0 and high>=0 and low+high==i and low*u+high*v==j)
            for z,point,mass in ((u,k,low),(v,k+1,high)):
                p[point]+=mass/total
                q[point]+=z*mass/total
        else:
            check(i*i*r**(2*k-1)<j*j<=i*i*r**(2*k+1))
            p[k]+=Q(i,total)
            q[k]+=Q(j,total)
    check(sum(p.values())==sum(q.values())==1)
    if split:
        check(all(p[j]*r**j==q[j] for j in p))
    return p,q


def compute(laws,grid,row,split,apply):
    n,j=row["n"],row["index"]
    radius=64*grid
    i=radius+j
    check(0<=i<2*radius+1)
    p,q=[apply(law,radius,n) for law in laws]
    pit=sum(p[i+1:])
    qit=sum(q[:i])
    missing=[S-sum(p),S-sum(q)]
    check(min(missing)>=0)
    delta=2*n*a.E
    answers=dict(n=n,index=j,missing=missing)
    if split:
        ratio=Q(grid+1,grid)**j
        under=ratio*Q(pit,S)+Q(qit+q[i],S)
        cap=ratio*(A+delta)+B+delta
        check((under>cap)==row["success"] and (ratio*UNIT)//1==row["weight_floor"])
        check(-((-cap*UNIT)//1)==row["required_ceiling"])
        answers.update(excluded=under>cap,floor=(under*UNIT)//1,gap_floor=((under-cap)*UNIT)//1)
    else:
        values={}
        for name,tie in (("given",Q(row["probability"])),("strict",Q(0)),("inclusive",Q(1))):
            check(0<=tie<=1)
            # Complements of known success masses upper-bound both error probabilities.
            false=1-(sum(p[:i])+(1-tie)*p[i])/S+delta
            miss=1-(sum(q[i+1:])+tie*q[i])/S+delta
            valid=false<=A and miss<=B
            if name=="given":
                check(valid==row["success"])
            values[name]=dict(false=-((-false*UNIT)//1),miss=-((-miss*UNIT)//1),valid=valid)
        answers.update(tests=values)
    return answers


def run(raw,packet):
    start=tick()
    report=load("scan")
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==h for k,h in report["files"].items()))
    check(report["unit"]==UNIT and Q(report["variation"])==a.E)
    counts=original(raw,packet)
    outcomes={}
    clocks={}
    with b.compiled() as (apply,meta):
        for label,items in report["grids"].items():
            now=tick()
            step=int(label)
            records={}
            for key,split in (("necessary",True),("single_pair",False)):
                tests=items[key]
                laws=expand(counts,step,tests["score"],split)
                n=tests["cut"]
                records[key]=[compute(laws,step,tests["rows"][str(length)],split,apply) for length in (n-1,n)]
                check([z["n"] for z in records[key]]==[n-1,n])
            outcomes[step]=records
            clocks[step]=elapsed(now)
    lower=max(z["n"] for row in outcomes.values() for z in row["necessary"] if z["excluded"])+1
    upper=min(z["n"] for row in outcomes.values() for z in row["single_pair"] if z["tests"]["given"]["valid"])
    check(lower==report["necessary"] and upper==report["single_pair"] and lower<=upper)
    return dict(source=sha256((HERE/"scan.json").read_bytes()).hexdigest(),unit=UNIT,scale=S,
                compiler=meta,necessary=lower,single_pair=upper,results=outcomes),dict(times=clocks,total=elapsed(start))


if __name__=="__main__":
    result,clock=run(*(Path(z).read_bytes() for z in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
