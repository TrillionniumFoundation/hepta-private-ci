"""Independently reconstruct the uniform suffix bounds, using rational test inequalities."""
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
from shutil import which
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_bellman import upper as a
from ..student_teacher_bellman import verify as v

HERE=Path(__file__).parent
S=1<<48
R=Q(1025,1024)
D=10**18
check=a.check
FILES=("PLAN.md","fit.json","verify.py","verify.cc","test_verify.py",
       "../student_teacher_bellman/upper.py","../student_teacher_round/polish.json",
       "../student_teacher_round/rechecked.json")


def up(v):
    return -((-v)//1)


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"check.so"
        subprocess.run([compiler,*flags,"verify.cc","-o",path],cwd=HERE,check=True)
        lib=ct.CDLL(str(path))
        fn=lib.to_next
        ptr=lambda typ,j:np.ctypeslib.ndpointer(typ,ndim=j,flags="C_CONTIGUOUS")
        fn.argtypes=[ct.c_int]*3+[ptr(np.int32,1),ptr(np.uint64,2),ptr(np.uint64,1),ptr(np.uint64,1)]
        fn.restype=ct.c_int
        meta=dict(flags=flags,binary=sha256(path.read_bytes()).hexdigest(),
                  compiler=sha256(compiler.read_bytes()).hexdigest(),
                  version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        def apply(width,moves,laws,source):
            check(laws.shape==(12,len(moves)+1))
            result=np.empty(width,dtype=np.uint64)
            check(fn(len(moves),width,len(source),moves,laws,source,result)==1)
            return result
        yield apply,meta


def recover(laws,model,side):
    labels=model["score"] if side==75 else [-x for x in model["score"]]
    powers=[R**x for x in labels]
    unique=sorted(set(labels),reverse=True)
    reverse={key:i for i,key in enumerate(unique)}
    q=model["upper"] if side==75 else model["inverse"]
    check((q[0]<q[1])==(side==75))
    means=[[],[]]
    kernel=[]
    error=2*a.a.E
    for event,hist in laws.values():
        den=sum(hist)
        mass=[0]*len(unique)
        for x,y in zip(labels,hist,strict=True):
            mass[reverse[x]]+=y
        center=sum(x*y for x,y in zip(powers,hist,strict=True))/den
        means[int(event)].append(center+error*(max(powers)-min(powers)))
        top=Q(q[int(event)],D)
        weights=[up(Q(m*S,den)*R**j/top) for j,m in zip(unique,mass,strict=True)]
        kernel.append(weights+[up(S*error*max(powers)/top)])
    check([up(D*max(row)) for row in means]==q)
    low,high=min(labels),max(labels)
    dx=np.array([z-low for z in unique],dtype=np.int32)
    ratio=R**low*D/min(q)
    return dict(step=0,span=high-low,high=high,edge=S,ratio=ratio,
                cap=Q((100-side)*q[0]+side*q[1],D*100),offset=dx,kernel=np.asarray(kernel,np.uint64),
                values=np.array([S],dtype=np.uint64))


def update(row,apply):
    span=row["span"]
    old=row["values"]
    width=span+len(old)
    full=np.zeros(width+span,dtype=np.uint64)
    full[span:width]=old
    edge=row["edge"]
    for j in range(width,len(full)):
        edge=-((-edge*1024)//1025)
        full[j]=edge
    row["values"]=apply(width,row["offset"],row["kernel"],full)
    row["edge"]=up(row["edge"]*row["ratio"])
    row["step"]+=1


def peak(row):
    return max(int(row["values"].max()),-((-row["edge"]*1024)//1025))


def test_one(n,cut,means,factors):
    u,v=means
    x,y=factors
    left=x*u**n*R**(-cut)
    right=y*v**n*R**(cut-1)
    check(left<=Q(1,1024)<left*R)
    return [cut,up(left*10**12),up(right*10**12),right<=Q(1,20)]


def prove(result,means,maxima,grid):
    report=result["decision"]
    factors=[Q(z["consistent"],grid) for z in result["bounds"]]
    accurate=[Q(z,S) for z in maxima]
    check(all(x<=y for x,y in zip(accurate,factors,strict=True)))
    n=report["first"]
    candidate=report["necessary"]
    uv=means[0]*means[1]
    target=factors[0]*factors[1]*20480/R
    check(target*uv**candidate<=1<target*uv**(candidate-1))
    check(set(map(int,report["rows"]))==set(range(candidate-1,n+1)))
    for key,entry in report["rows"].items():
        j=int(key)
        check(test_one(j,entry[0],means,factors)==entry and entry[-1]==(j==n))
    gate=report["rows"][str(n)][0]
    alternative=test_one(n,gate,means,accurate)
    check(alternative[-1])
    return dict(maxima=maxima,n=n,cut=gate,checked=alternative)


def run(raw,packet):
    stamp=v.tick()
    files=identity()
    source=read("fit")
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==h for k,h in source["files"].items()))
    model=read("../student_teacher_round/polish")["chosen"]["model"]
    laws=a.source(raw,packet)
    records=[recover(laws,model,z) for z in (75,95)]
    means=[row["cap"] for row in records]
    check(means==[Q(x["cap"]) for x in source["settings"]])
    result={}
    with compiled() as (apply,meta):
        for k in sorted(map(int,source["results"])):
            for row in records:
                while row["step"]<k:
                    update(row,apply)
            result[k]=prove(source["results"][str(k)],means,[peak(row) for row in records],source["scale"])
            print(k,result[k]["n"],file=sys.stderr,flush=True)
    check(files==identity())
    return dict(files=files,results=result,scale=S,unit=10**12,compiler=meta),dict(total=v.elapsed(stamp))


if __name__=="__main__":
    report,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes())
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(report,indent=2,sort_keys=True))
