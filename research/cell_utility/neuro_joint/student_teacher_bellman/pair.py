"""A legal two-period budget adversary can leave the one-period class."""
from contextlib import contextmanager
import ctypes
from hashlib import sha256
import json
from pathlib import Path
from shutil import which
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import kernel as a
from . import scan as first

np,check,t,HERE,S=a.np,a.check,a.t,a.HERE,a.S
FILES=("PLAN.md","AVERAGE.md","envelope.cc","pair.py","test_pair.py","scan.py","kernel.py",
       "scan_64.json","verified_64.json","../student_teacher_overlap/scan.json")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def read(key):
    return json.loads((HERE/(key+".json")).read_bytes())


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"average.so"
        subprocess.run([compiler,*flags,"envelope.cc","-o",target],cwd=HERE,check=True)
        lib=ctypes.CDLL(str(target))
        f=lib.envelope
        ptr=lambda typ,n:np.ctypeslib.ndpointer(typ,ndim=n,flags="C_CONTIGUOUS")
        f.argtypes=[ctypes.c_int]*3+[ptr(np.int32,1),ptr(np.uint64,2),ptr(np.uint64,1),ptr(np.uint64,2)]
        f.restype=ctypes.c_int
        meta=t.metadata(target.read_bytes())
        meta.update(flags=flags,compiler=sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        def advance(up,kernel,values):
            shifts,matrix=kernel
            check(matrix.shape==(len(shifts),12))
            dest=np.empty((2,len(values)),dtype=np.uint64)
            check(f(int(up),len(values),len(shifts),shifts,matrix,values,dest)==1)
            return dest
        yield advance,meta


def mix(parts,share,side):
    x,y=parts
    check(0<=share<=100 and side in (75,95))
    value=(x*(100-share)+y*share)//100
    return np.maximum(value,x if side==75 else y)


def two(step,kernel,state,side):
    last=step(False,kernel,state)
    choices=[]
    for first_cap in (2*side-100,side,100):
        second=mix(last,2*side-first_cap,side)
        initial=step(False,kernel,second)
        choices.append(mix(initial,first_cap,side))
    return np.maximum.reduce(choices)


def proof(step,rows,grid,side,n,cut,suffixes):
    labels,_=a.source(grid)
    item=a.guard(grid,side,labels,rows)
    kernel,initial=item["kernel"],item["state"]
    x=-cut if side==75 else cut-1
    radius=item["info"]["radius"]
    reports={}
    latest=0
    check(suffixes==sorted(set(suffixes)) and all(0<k<=n and k%2==0 for k in suffixes))
    for k in suffixes:
        for _ in range((k-latest)//2):
            initial=two(step,kernel,initial,side)
        latest=k
        value=initial
        for _ in range(n-k):
            value=mix(step(False,kernel,value),side,side)
        terminal=int(value[radius+x])
        # Any optimizing nominal path can be used on the true law. Charge coupling errors.
        threat=a.Q(terminal,S)-2*n*a.E
        reports[k]=dict(raw=terminal,lower=max(0,(threat*a.R)//1),violated=threat>a.GOAL[side])
        print(side,k,reports[k],file=sys.stderr,flush=True)
        if reports[k]["violated"]:
            break
    return reports


def run(raw,packet,suffixes):
    now=t.start()
    files=identity()
    model=read("scan_64")["results"]["64"]
    check(read("verified_64")["source"]["scan_64"]==files["scan_64.json"])
    n=model["earliest"]
    check(n==1161)
    cut=model["rows"][str(n)]["threshold"]
    rows=a.original(raw,packet)
    result={}
    clocks={}
    with compiled() as (step,meta):
        for side in a.SIDES:
            stamp=t.start()
            result[side]=proof(step,rows,64,side,n,cut,suffixes)
            clocks[side]=t.elapsed(stamp)
    check(files==identity())
    return dict(files=files,n=n,threshold=cut,scale=S,unit=a.R,compiler=meta,risks=result,
                requested=suffixes),dict(total=t.elapsed(now),sides=clocks)


if __name__=="__main__":
    record,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes(),list(map(int,sys.argv[4:])))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(record,indent=2,sort_keys=True))
