"""A second quantizer with an inverted likelihood grid, independent of full.py."""
from bisect import bisect_left
from collections import defaultdict
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from shutil import which
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import numpy as np
from ..student_teacher_overlap import power as gmp

HERE=Path(__file__).parent
R,S,T=11264,1<<63,(1728<<48)**48
E=Q(297,1<<45)
U=10**15
SOURCES=("hidden","one","independent","sizes")
FILES=("full.json","invert.cc","check.py","test_check.py","ZERO.md")
check=gmp.check


def tick():
    return time.process_time_ns(),time.monotonic_ns()


def clock(t):
    x,y=tick()
    return dict(cpu=x-t[0],wall=y-t[1])


def read(s):
    return json.loads((HERE/(s+".json")).read_bytes())


def observations(raw,packet):
    check(len(raw)==4*20825*360 and sha256(raw).hexdigest()==read("../student_teacher_decide/laws")["mass"])
    check(sha256(packet).hexdigest()==read("../student_teacher_duo/selection")["packet"]["digest"])
    cuts=read("../student_teacher_separate/fit")["cuts"]
    moves=struct.unpack_from("<20825h",packet)
    whole=[]
    scores=[[0]*4 for _ in range(2141)]
    eight=[[0]*4 for _ in range(8)]
    for j,move in enumerate(moves):
        check(-1070<=move<=1070)
        part=[]
        for t in range(4):
            i=360*(t*20825+j)
            a=int.from_bytes(raw[i:i+360],"little")
            scores[move+1070][t]+=a
            eight[bisect_left(cuts,move)][t]+=a
            part.append(a)
        whole.append(part)
    result=dict(eight=eight,integer=scores,histogram=whole)
    for block in result.values():
        check(all(sum(row)==T for row in zip(*block,strict=True)))
    return result


def masses(block):
    pair=read("../student_teacher_ratio/fit")
    labels=[[SOURCES.index(z) for z in key.split("_")] for key in pair["labels"]]
    check(len(set(map(tuple,labels)))==len(labels)==12)
    check(all(i==j or (i<2)!=(j<2) for i,j in labels))
    first=np.empty((len(block),8),np.uint64)
    for pos,(weights,pct) in enumerate(zip(pair["choices"],(75,95),strict=True)):
        fav=lambda i,j:i>=2>j
        coefficients=[v*(pct if fav(i,j) else 100-pct) for v,(i,j) in zip(weights,labels,strict=True)]
        den=100*(1<<46)
        check(sum(coefficients)==den and min(coefficients)>=0)
        check(sum(v for v,(i,j) in zip(coefficients,labels) if fav(i,j))==pct*(1<<46))
        for k,row in enumerate(block):
            a=[0]*4
            for v,(i,j) in zip(coefficients,labels):
                a[j]+=v*row[i]
            first[k,4*pos:4*pos+4]=[(v*S)//(den*T) for v in a]
    second=np.asarray([[(x*S)//T for x in row] for row in block],np.uint64)
    return first,second


def ladder():
    p=S
    q=1
    out=[]
    for _ in range(R+1):
        out.append((p+q-1)//q)
        p*=256
        q*=257
    check(out[0]==S and out[-1]==1)
    return out


@contextmanager
def program():
    cc=Path(which("g++"))
    flags=["-std=c++17","-O3","-shared","-fPIC","-Wall","-Werror","-Wextra"]
    with TemporaryDirectory() as tmp:
        obj=Path(tmp)/"invert.so"
        subprocess.run([cc,*flags,"invert.cc","-o",obj],cwd=HERE,check=True)
        f=ct.CDLL(str(obj)).bins
        array=lambda n:np.ctypeslib.ndpointer(np.uint64,ndim=n,flags="C_CONTIGUOUS")
        f.argtypes=[ct.c_uint,array(2),array(2),array(1),array(3)]
        f.restype=ct.c_int
        def compute(edge,x,y):
            n=len(x)
            check(x.shape==(n,8) and y.shape==(n,4) and len(edge)==R+1)
            dst=np.zeros((2,R+1,3),np.uint64)
            check(f(n,x,y,np.asarray(edge,np.uint64),dst)==0)
            check(int(dst[:,:,2].sum())==n*n)
            return dst
        yield compute,dict(flags=flags,compiler=sha256(cc.read_bytes()).hexdigest(),
                         object=sha256(obj.read_bytes()).hexdigest())


def project(out,edge):
    p,q=defaultdict(int),defaultdict(int)
    discarded=0
    for flip,items in enumerate(out.tolist()):
        for j,(a,b,count) in enumerate(items):
            if not j:
                check(b==0)
                discarded+=count
                continue
            if not count:
                check(a==b==0)
                continue
            lo,hi=edge[j],edge[j-1]
            check(hi>lo and lo*a<=S*b<=hi*a and a>=b>0)
            for k,m in ((j,a*hi-S*b),(j-1,S*b-a*lo)):
                # Split at rational endpoints. Lower only the smaller component
                # to the exact ratio. Floor each summand separately.
                large=m//(hi-lo)
                small=(m<<(8*k))//((hi-lo)*257**k)
                if flip:
                    q[k]+=large
                    p[k]+=small
                else:
                    p[-k]+=large
                    q[-k]+=small
    missing=[S-sum(d.values()) for d in (p,q)]
    # One component can round to zero even if its counterpart has appreciable mass.
    # Those cells have zero overlap under the lowered laws. Preserve their marginal debit.
    outside=[int(out[j,0,0]) for j in (0,1)]
    remainder=[a-b for a,b in zip(missing,outside,strict=True)]
    check(min(remainder)>=0 and max(remainder)*10**9<S)
    laws=[{k:Q(v,S) for k,v in d.items() if v} for d in (p,q)]
    record=dict(discarded=discarded,missing=missing,outside=outside,remainder=remainder,
                terms=list(map(len,laws)),
                digest=sha256(out.astype("<u8").tobytes()).hexdigest())
    return laws,record


def excluded(n,laws,apply):
    radius=32768
    p,q=[apply(v,radius,n) for v in laws]
    margin=2*n*E
    low,high=Q(1,1024)+margin,Q(1,20)+margin
    j=len(p)-1
    false=0
    while j and false+p[j]<=S*low:
        false+=p[j]
        j-=1
    check(j and false<=S*low<false+p[j])
    miss=sum(q[:j+1])
    weight=Q(257,256)**(j-radius)
    overlap=(weight*false+miss)/S
    cap=weight*low+high
    return dict(n=n,index=j-radius,missing=[S-sum(v) for v in (p,q)],
                false=false,miss=miss,overlap=(overlap*U)//1,cap=ceil(cap*U),
                excess=((overlap-cap)*U)//1,excluded=overlap>cap)


def audit(raw,packet):
    stamp=tick()
    first=read("full")
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==v for k,v in first["files"].items()))
    files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    check(first["polynomial_scale"]==gmp.S==S and Q(first["variation"])==E)
    data=observations(raw,packet)
    edge=ladder()
    times=dict(prepare=clock(stamp))
    rows={}
    with program() as (join,meta),gmp.compiled() as (apply,details):
        for key,table in data.items():
            start=tick()
            old=first["results"][key]
            check(len(table)**2==old["size"])
            laws,book=project(join(edge,*masses(table)),edge)
            stages=dict(aggregate=clock(start))
            start=tick()
            left=old["bound"]["necessary"]-1
            right=944
            startrow=excluded(left,laws,apply)
            check(startrow["excluded"] and not excluded(right,laws,apply)["excluded"])
            while right-left>1:
                mid=(right+left)//2
                if excluded(mid,laws,apply)["excluded"]:
                    left=mid
                else:
                    right=mid
            rows[key]=dict(reproduced=startrow,verified=excluded(left,laws,apply),
                           next_trial=excluded(right,laws,apply),necessary=left+1,**book)
            stages["power"]=clock(start)
            times[key]=stages
            print(key,left+1,file=sys.stderr,flush=True)
    times["total"]=clock(stamp)
    return dict(files=files,compiler=meta,gmp=details,scale=S,unit=U,results=rows),times


if __name__=="__main__":
    answer,elapsed=audit(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(elapsed,indent=2,sort_keys=True),file=out)
    print(json.dumps(answer,indent=2,sort_keys=True))
