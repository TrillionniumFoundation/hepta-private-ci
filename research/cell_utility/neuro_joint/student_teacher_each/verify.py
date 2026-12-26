"""Direct outward verification on a different radius and 72 unmerged cells."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from fractions import Fraction as Q
from math import ceil
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
import json
import sys
import numpy as np
from ..student_teacher_bins import design as fit

HERE=Path(__file__).parent
c=fit.c
check=c.check
S=1<<49
W=18000
U=10**15
B=Q(10017,10000)


def weights(raw,packet):
    obj=c.read("../student_teacher_bins/design")
    entry=obj["records"][obj["chosen"]]
    body=int.from_bytes(bytes.fromhex(entry["packet"]),"little")
    check(body%256==120)
    x=[1+((body>>(8+12*j))&4095) for j in range(15)]
    body>>=188
    scores=[]
    for _ in range(72):
        scores.append((body+4096)%8192-4096)
        body>>=13
    check(body==0 and len(set(scores))==66)
    table=c.observations(raw,packet)["integer"]
    parts=fit.distributions(table,x[:8],x[8:])
    records=sorted(parts.values(),key=lambda row:not row[0])
    check(sum(hit for hit,q in records[:4])==4 and not any(hit for hit,q in records[4:]))
    masses=np.asarray([[ceil(Q(v*S,c.T*c.T)) for v in row] for _,row in records],np.uint64)
    return np.array(scores,np.int32),masses


@contextmanager
def upper():
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    cc=Path(which("g++"))
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"check.so"
        subprocess.run([cc,*flags,"upper.cc","-o",path],cwd=HERE,check=True)
        fn=ct.CDLL(str(path)).increase
        ptr=lambda t,n:np.ctypeslib.ndpointer(t,ndim=n,flags="C_CONTIGUOUS")
        fn.argtypes=[ct.c_int,ct.c_int,ptr(np.int32,1),ptr(np.uint64,2),ptr(np.uint64,1),ct.c_uint64]
        fn.restype=ct.c_int
        yield fn,dict(compiler=sha256(cc.read_bytes()).hexdigest(),flags=flags,
                      version=subprocess.check_output([cc,"-dumpfullversion"]).decode().strip(),
                      digest=sha256(path.read_bytes()).hexdigest())


def solve(side,n,moves,mass,step):
    sign=1 if side==75 else -1
    shifts=sign*moves
    check(shifts.shape==(72,) and mass.shape==(12,72))
    mgf=[sum(int(w)*B**int(z) for w,z in zip(row,shifts,strict=True))/S for row in mass]
    f,r=max(mgf[:4]),max(mgf[4:])
    cap=max((side*f+(100-side)*r)/100,r if side==75 else f)
    check(cap<=1)
    floor=ceil(S/B**W)
    state=np.full(2*W+1,floor,dtype=np.uint64)
    state[W:]=S
    for _ in range(n):
        check(step(side,len(state),shifts,mass,state,floor)==1)
    cuts={}
    for k in (2165,2166,2167,2168,2169):
        start=W+(-k if sign==1 else k-1)
        cuts[k]=ceil(U*(Q(int(state[start]),S)+2*n*c.E))
    return dict(floor=floor,moment=ceil(cap*U),upper=cuts)


def two_period(raw,packet,n,cut):
    # A pair of future caps 1 and 2p-1 can be committed at a pair boundary
    # in either order. Retain the ordinary two-step option at every boundary.
    from . import scan as s
    score,laws=s.model(raw,packet)
    kernel,state,info,_,_=s.guard(score,laws,75)
    suffix=64
    with s.compiled() as (fn,meta):
        for _ in range(suffix//2):
            other=state.copy()
            fn(75,kernel,other,True)
            fn(75,kernel,state)
            fn(75,kernel,state)
            np.maximum(state,other,out=state)
        for _ in range(n-suffix):
            fn(75,kernel,state)
    prices={}
    for h in range(cut,cut+3):
        x=Q(int(state[s.W-h]),s.S)-2*n*c.E
        prices[h]=dict(lower=(x*U)//1,violates=x>Q(1,1024))
    return dict(suffix=suffix,certificates=prices,compiler=meta)


def run(raw,packet):
    stamp=c.tick()
    files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in ("scan.json","verify.py","upper.cc",
              "../student_teacher_bins/design.py","../student_teacher_bins/mixtures.py")}
    record=json.loads((HERE/"scan.json").read_bytes())
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==v for k,v in record["files"].items()))
    check(record["earliest"]==889 and record["records"]["889"]["certified"]==[2166,2168])
    score,laws=weights(raw,packet)
    clocks=dict(prepare=c.clock(stamp))
    data={}
    with upper() as (fn,meta):
        for side in (75,95):
            now=c.tick()
            data[side]=solve(side,889,score,laws,fn)
            clocks[str(side)]=c.clock(now)
            print(side,data[side],file=sys.stderr,flush=True)
    for h in range(2166,2169):
        check(data[75]["upper"][h]*1024<=U and data[95]["upper"][h]*20<=U)
    now=c.tick()
    witness=two_period(raw,packet,889,2166)
    clocks["pair"]=c.clock(now)
    clocks["total"]=c.clock(stamp)
    return dict(files=files,upper=data,pair=witness,unit=U,scale=S,radius=W,compiler=meta),clocks


if __name__=="__main__":
    answer,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,indent=2,sort_keys=True),file=f)
    print(json.dumps(answer,indent=2,sort_keys=True))
