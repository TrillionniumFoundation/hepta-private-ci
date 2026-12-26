"""A lower bound for two unrestricted four-symbol histograms under the original hard pair."""
from collections import defaultdict
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from shutil import which
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_overlap import verify as prior

HERE=Path(__file__).parent
R=4096
D=1<<40
S=1<<62
GRID=Q(257,256)
A=Q(1,1024)
B=Q(1,20)
U=10**15
check,law=prior.check,prior.a
FILES=("PLAN.md","__init__.py","full.py","aggregate.cc","test_full.py",
       "../student_teacher_overlap/power.py","../student_teacher_overlap/poly.cc",
       "../student_teacher_overlap/verify.py","../student_teacher_overlap/verified.json",
       "../student_teacher_ratio/fit.json","../student_teacher_duo/selection.json",
       "../student_teacher_decide/laws.json","../student_teacher_separate/audit.py")


def identity():
    return {f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}


def assignments():
    fixed=json.loads((HERE/"../student_teacher_ratio/fit.json").read_text())
    result=[]
    for rate,counts in zip((75,95),fixed["choices"],strict=True):
        coeff=[[0]*4 for _ in range(4)]
        for label,k in zip(fixed["labels"],counts,strict=True):
            i,j=[law.NAMES.index(x) for x in label.split("_")]
            outside=(i>=2 and j<2)
            coeff[i][j]+=k*(rate if outside else 100-rate)
        check(sum(map(sum,coeff))==100*law.D)
        check(sum(sum(z[:2]) for z in coeff[2:])==rate*law.D)
        result.append(coeff)
    return result


def cells(raw,packet):
    _,totals,_,_=law.old.read(raw,packet)
    _,compact=law.project(law.read("fit"),totals)
    # Raw order H,O,I,S. Each of the 4*20,825 masses occupies exactly 360 bytes.
    check(law.NAMES==("hidden","one","independent","sizes") and len(raw)==4*20825*360)
    entries=[int.from_bytes(raw[i:i+360],"little") for i in range(0,len(raw),360)]
    complete=[entries[i:i+20825] for i in range(0,len(entries),20825)]
    rows=dict(eight=list(compact.values()),integer=totals,histogram=complete)
    for x in rows.values():
        check(len(x)==4 and all(sum(z)==law.T and min(z)>=0 for z in x))
    return rows


def quantize(rows):
    n=len(rows[0])
    check(all(len(z)==n for z in rows))
    square=np.array([[S*y//law.T for y in xs] for xs in zip(*rows,strict=True)],np.uint64)
    sides=[]
    for terms in assignments():
        result=[]
        for xs in zip(*rows,strict=True):
            aggregated=[sum(x*t[j] for x,t in zip(xs,terms,strict=True)) for j in range(4)]
            den=100*law.D*law.T
            result.append([S*y//den for y in aggregated])
        sides.append(np.array(result,np.uint64))
    return sides[0],sides[1],square


@lru_cache(None)
def ladder():
    data=[ceil(D*GRID**k) for k in range(-R,R+1)]
    check(data[0]>0 and data[-1]<1<<64 and data[R]==D)
    check(all(x<y for x,y in zip(data,data[1:])))
    return np.array(data,np.uint64)


@contextmanager
def compiled():
    cc=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"aggregate.so"
        subprocess.run([cc,*flags,"aggregate.cc","-o",target],cwd=HERE,check=True)
        fn=ct.CDLL(str(target)).aggregate
        ptr=lambda n:np.ctypeslib.ndpointer(np.uint64,ndim=n,flags="C_CONTIGUOUS")
        fn.argtypes=[ct.c_int,ptr(2),ptr(2),ptr(2),ptr(1),ptr(2)]
        fn.restype=ct.c_int
        def join(p,q,second):
            n=len(p)
            check(p.shape==q.shape==second.shape==(n,4))
            out=np.zeros((2*R+1,3),dtype=np.uint64)
            check(fn(n,p,q,second,ladder(),out)==1)
            result=out.tolist()
            x,y,c=map(sum,zip(*result,strict=True))
            check(x<=S and y<=S and c==n*n)
            return result
        yield join,dict(version=subprocess.check_output([cc,"-dumpfullversion"]).decode().strip(),
                        options=flags,compiler=sha256(cc.read_bytes()).hexdigest(),image=sha256(target.read_bytes()).hexdigest())


def split(data):
    # Rounded endpoints lie ABOVE exact powers. Shift both subatom ratios down to
    # exact powers after splitting. This preserves P and can only reduce Q.
    cuts=ladder().tolist()
    weights=defaultdict(Q)
    for i,(x,y,count) in enumerate(data[:-1]):
        if not x:
            check(y==count==0)
            continue
        u,v=cuts[i:i+2]
        check(count>0 and x*u<=D*y<x*v)
        weights[i-R]+=Q(v*x-D*y,(v-u)*S)
        weights[i-R+1]+=Q(D*y-u*x,(v-u)*S)
    check(min(weights.values())>=0)
    # Floor to the polynomial grid for each of the two laws individually.
    left={k:Q((z*prior.S)//1,prior.S) for k,z in weights.items()}
    right={k:Q((z*GRID**k*prior.S)//1,prior.S) for k,z in weights.items()}
    losses=[]
    for j,side in enumerate((left,right)):
        keep=sum(z[j] for z in data[:-1])
        check(sum(side.values())<=Q(keep,S)<=1)
        losses.append(int(prior.S*(1-sum(side.values()))))
    return (left,right),dict(kept=sum(z[2] for z in data[:-1]),discarded=data[-1],
                             missing=losses,terms=len(weights),min=min(weights),max=max(weights),
                             digest=sha256(np.asarray(data,dtype="<u8").tobytes()).hexdigest())


def witness(laws,n,apply):
    radius=64*256
    p,q=[apply(row,radius,n) for row in laws]
    # Propose a price by finding the P tail crossing. The proposal need not maximize the gap.
    delta=2*n*law.E
    target=((A+delta)*prior.S)//1
    tail=0
    for j in range(len(p)-1,-1,-1):
        if tail+p[j]>target:
            break
        tail+=p[j]
    check(tail<=target<tail+p[j] and tail==sum(p[j+1:]))
    price=GRID**(j-radius)
    hit=sum(q[:j+1])
    value=Q(hit,prior.S)+price*Q(tail,prior.S)
    limit=B+delta+price*(A+delta)
    return dict(n=n,index=j-radius,price=(price*U)//1,paid_tail=tail,miss_tail=hit,
                missing=[prior.S-sum(x) for x in (p,q)],overlap=(value*U)//1,limit=ceil(limit*U),
                excess=((value-limit)*U)//1,excluded=value>limit)


def scan(laws,apply):
    lo=1
    hi=944
    rows={}
    def test(n):
        if n not in rows:
            rows[n]=witness(laws,n,apply)
        return rows[n]["excluded"]
    check(test(lo) and not test(hi))
    while hi-lo>1:
        mid=(hi+lo)//2
        if test(mid):
            lo=mid
        else:
            hi=mid
    check(test(lo) and not test(hi))
    return dict(necessary=lo+1,verified=rows[lo],next_trial=rows[hi],tested=len(rows))


def run(raw,packet):
    mark=prior.tick()
    files=identity()
    tables=cells(raw,packet)
    clocks=dict(prepare=prior.elapsed(mark))
    report={}
    with compiled() as (join,build),prior.b.compiled() as (apply,gmp):
        for name,table in tables.items():
            now=prior.tick()
            arrays=quantize(table)
            data=join(*arrays)
            laws,summary=split(data)
            cost=prior.elapsed(now)
            now=prior.tick()
            record=scan(laws,apply)
            clocks[name]=dict(aggregate=cost,bound=prior.elapsed(now))
            report[name]=dict(size=len(table[0])**2,table=summary,bound=record)
            print(name,record["necessary"],file=sys.stderr,flush=True)
    check(report["eight"]["bound"]["necessary"]==944)
    check(files==identity())
    clocks["total"]=prior.elapsed(mark)
    return dict(files=files,unit=U,compiler=build,gmp=gmp,ladder=D,cell_scale=S,
                polynomial_scale=prior.S,variation=str(law.E),results=report),clocks


if __name__=="__main__":
    result,timing=run(*(Path(z).read_bytes() for z in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as target:
        print(json.dumps(timing,indent=2,sort_keys=True),file=target)
    print(json.dumps(result,indent=2,sort_keys=True))
