"""Build a legal allocation and compute its terminal error by forward transport."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from shutil import which
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import upper as a
from . import verify as v

np,check,Q,HERE=a.np,a.check,a.Q,a.HERE
S=1<<62
FILES=("PLAN.md","AVERAGE.md","pair.json","forward.cc","forward.py","test_forward.py","upper.py",
       "verified_64.json","scan_64.json","../student_teacher_overlap/scan.json")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"forward.so"
        subprocess.run([compiler,*flags,"forward.cc","-o",target],cwd=HERE,check=True)
        dll=ct.CDLL(str(target))
        kernel=dll.verify_pair
        ptr=lambda typ,n:np.ctypeslib.ndpointer(typ,ndim=n,flags="C_CONTIGUOUS")
        kernel.argtypes=[ct.c_int]*5+[ptr(np.int32,1),ptr(np.uint64,2),ptr(np.uint8,2),ct.c_int,ptr(np.uint64,1)]
        kernel.restype=ct.c_int
        meta=dict(flags=flags,binary=sha256(target.read_bytes()).hexdigest(),compiler=sha256(compiler.read_bytes()).hexdigest(),
                  version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        def simulate(n,suffix,radius,c,moves,masses):
            check(masses.shape==(len(moves),12))
            tape=np.empty((n+suffix,2*radius+1),dtype=np.uint8)
            log=np.zeros(12,dtype=np.uint64)
            check(kernel(n,suffix,radius,c,len(moves),moves,masses,tape,tape.nbytes,log)==1)
            budget=tape>>6
            check((budget[:n-suffix]==1).all())
            if suffix:
                branches=budget[n-suffix:].reshape(-1,4,2*radius+1)
                check((branches[:,0]<=2).all())
                for k in range(3):
                    check((branches[:,k+1]==2-k).all())
            return dict(backward=int(log[0]),forward=int(log[1]),missing=int(log[2]),bytes=tape.nbytes,
                        digest=sha256(tape).hexdigest(),active_states=log[3:].reshape(3,3).tolist())
        yield simulate,meta


def run(raw,packet):
    start=v.tick()
    files=identity()
    pair=v.read("pair")
    check(pair["risks"]["75"]["64"]["violated"] and pair["n"]==1161 and pair["threshold"]==236)
    laws=a.source(raw,packet)
    labels=v.read("../student_teacher_overlap/scan")["grids"]["64"]["single_pair"]["score"]
    moves=sorted(set(labels))
    rows=[]
    for event,weights in sorted(laws.values(),key=lambda z:z[0]):
        check(event==(len(rows)>=8))
        masses={k:0 for k in moves}
        for x,k in zip(weights,labels,strict=True):
            masses[k]+=x
        rows.append([S*masses[k]//sum(weights) for k in moves])
    with compiled() as (fn,meta):
        out=fn(1161,64,4096,236,np.asarray(moves,dtype=np.int32),np.ascontiguousarray(np.array(rows,np.uint64).T))
    lower=Q(out["forward"],S)-2*1161*a.a.E
    check(lower>Q(1,1024) and files==identity())
    return dict(files=files,compiler=meta,radius=4096,n=1161,suffix=64,cut=236,unit=a.R,scale=S,
                lower=(lower*a.R)//1,proof=out),dict(total=v.elapsed(start))


if __name__=="__main__":
    result,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes())
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
