"""Necessary and sufficient integer cuts for a frozen 72-cell statistic."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from fractions import Fraction as Q
from math import ceil
from pathlib import Path
from shutil import which
import json
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np

from ..student_teacher_bins import audit as a
from ..student_teacher_survey import gate as g

HERE=Path(__file__).parent
c=a.c
check=c.check
U=10**15
S=1<<46
W=20000
CENTER=6000
MIN=727
MAX=1290
BASE=Q(10017,10000)
GOALS={75:1024,95:20}
FILES=("PLAN.md","__init__.py","lower.cc","scan.py","test_scan.py",
       "../student_teacher_bins/design.json","../student_teacher_bins/audit.json","../student_teacher_bins/audit.py",
       "../student_teacher_bins/bound.json","../student_teacher_joint/check.py",
       "../student_teacher_bellman/scan_256.json","../student_teacher_pilot/price.json")


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def model(raw,packet):
    proof=read("../student_teacher_bins/audit")
    fixed=read("../student_teacher_bins/design")
    record=fixed["records"][proof["chosen"]]
    check(proof["source"]==identity()["../student_teacher_bins/design.json"])
    check(proof["chosen"]=="9x8-60-refined-13" and record["proof"]["length"]==MAX)
    check(read("../student_teacher_bins/bound")["results"]["integer"]["necessary"]==MIN)
    axes,score=a.unpack(record)
    table=c.observations(raw,packet)["integer"]
    laws=sorted(a.path_laws(table,axes))
    check(len(laws)==12 and sum(x for x,y in laws)==4)
    check(all(sum(q)==c.T**2 and len(q)==len(score)==72 for x,q in laws))
    return score,[q for x,q in laws]


@contextmanager
def compiled():
    cc=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as root:
        path=Path(root)/"advance.so"
        subprocess.run([cc,*flags,"lower.cc","-o",path],cwd=HERE,check=True)
        lib=ct.CDLL(str(path))
        fn=lib.advance
        ptr=lambda n,t:np.ctypeslib.ndpointer(t,ndim=n,flags="C_CONTIGUOUS")
        fn.argtypes=[ct.c_int]*3+[ptr(1,np.int32),ptr(2,np.uint64),ptr(1,np.uint64),ct.c_int,ct.c_int]
        fn.restype=ct.c_int
        def apply(side,kernel,state,pair=False):
            jumps,terms=kernel
            check(terms.shape==(len(jumps),12) and side in GOALS)
            x,y=(100,2*side-100) if pair else (0,0)
            check(fn(side,len(state),len(jumps),jumps,terms,state,x,y)==1)
        yield apply,dict(compiler=sha256(cc.read_bytes()).hexdigest(),flags=flags,
                         version=subprocess.check_output([cc,"-dumpfullversion"]).decode().strip(),
                         digest=sha256(path.read_bytes()).hexdigest())


def guard(score,laws,side):
    sign=1 if side==75 else -1
    moves=sorted(set(sign*x for x in score))
    powers=[a.power(BASE,sign*v)[1] for v in score]
    moments=[Q(sum(x*y for x,y in zip(row,powers,strict=True)),c.T*c.T*a.S) for row in laws]
    x,y=max(moments[:8]),max(moments[8:])
    cap=max(x if side==75 else y,((100-side)*x+side*y)/100)
    check(cap<1 and len(moves)==66)
    weights=[[sum(x for x,z in zip(row,score,strict=True) if sign*z==s)*S//(c.T*c.T)
              for row in laws] for s in moves]
    jumps=np.array(moves,np.int32)
    matrix=np.array(weights,np.uint64)
    loss=S-min(map(sum,zip(*weights,strict=True)))
    check(0<=loss<=len(moves))
    # A nominal crossing from x<=CENTER into the upper overflow or a return from
    # below -W to zero can each be charged once to the first exit.
    spill=sum(Q(a.power(BASE,z)[1],a.S) for z in (-W,CENTER-W))
    step=Q(loss+1,S)
    initial=(np.arange(-W,W+1)>=0).astype(np.uint64)*S
    info=dict(side=side,moment=ceil(cap*U),count=len(moves),loss=loss,spill=ceil(spill*U),
              digest=sha256(matrix.astype("<u8").tobytes()).hexdigest())
    return (jumps,matrix),initial,info,step,spill


def interval(item,x,n):
    check(abs(x)<=CENTER)
    _,state,_,step,spill=item
    y=Q(int(state[x+W]),S)
    drift=2*n*c.E
    return [max(0,(y-drift)*U//1),min(U,ceil((y+n*step+spill+drift)*U))]


def edge(item,n,upper):
    # Largest offset with a passing upper bound or without a proved violation.
    d=GOALS[item[2]["side"]]
    lo,hi=-CENTER,CENTER
    def possible(x):
        return d*interval(item,x,n)[int(upper)]<=U
    check(possible(lo) and not possible(hi))
    while hi-lo>1:
        k=(lo+hi)//2
        if possible(k):
            lo=k
        else:
            hi=k
    return lo


def band(pair,n):
    return [[-edge(pair[0],n,t),1+edge(pair[1],n,t)] for t in (False,True)]


def compare(pair,n,h):
    return [interval(item,x,n) for item,x in zip(pair,(-h,h-1),strict=True)]


def run(raw,packet):
    stamp=c.tick()
    files=identity()
    score,paths=model(raw,packet)
    pair=[guard(score,paths,side) for side in GOALS]
    rows={}
    uncertain=[]
    first=None
    history=sha256()
    with compiled() as (step,meta):
        prepared=c.clock(stamp)
        start=c.tick()
        for n in range(1,MAX+1):
            for kernel,state,book,delta,loss in pair:
                step(book["side"],kernel,state)
            if n<MIN:
                continue
            possible,verified=band(pair,n)
            check(possible[0]<=verified[0] and possible[1]>=verified[1])
            history.update(struct.pack("<5i",n,*possible,*verified))
            ok=verified[0]<=verified[1]
            cut=verified[0] if ok else possible[0]
            line=dict(possible=possible,certified=verified,cut=cut,risks=compare(pair,n,cut),
                      previous=compare(pair,n,cut-1))
            if n==MIN or n%25==0:
                print(n,possible,verified,file=sys.stderr,flush=True)
                rows[n]=line
            if ok:
                first=n
                rows[n]=line
                if n>MIN:
                    rows[n-1]=previous
                break
            if possible[0]<=possible[1]:
                uncertain.append(n)
            else:
                check(1024*line["previous"][0][0]>U and 20*line["risks"][1][0]>U)
            previous=line
        solving=c.clock(start)
    check(first is not None and files==identity())
    fees=g.bill(first,166,Q(read("../student_teacher_pilot/price")["tree"]))
    return dict(files=files,compiler=meta,thresholds=history.hexdigest(),unit=U,scale=S,
                source_error=str(c.E),radius=W,center=CENTER,ratio=str(BASE),laws=[q[2] for q in pair],
                minimum=MIN,earliest=first,uncertain=uncertain,records=rows,
                wire=str(fees[0]),cpu=str(fees[1]),fee=str(fees[2])),dict(
                    prepare=prepared,solve=solving,total=c.clock(stamp))


if __name__=="__main__":
    answer,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,indent=2,sort_keys=True),file=f)
    print(json.dumps(answer,indent=2,sort_keys=True))
