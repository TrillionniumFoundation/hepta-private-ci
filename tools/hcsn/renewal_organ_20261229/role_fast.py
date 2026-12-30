"""Optional exact AVX2 tile and bounded row cache for role_replay.py."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import ctypes
import json
import sys
import tempfile
import subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import role_replay as rr
check=rr.check


@contextmanager
def build():
    flags=next(l for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('flags'))
    check({'avx2','fma'}.issubset(flags.split()),"AVX2/FMA Linux target")
    with tempfile.TemporaryDirectory() as td:
        lib=Path(td)/'librole.so'
        subprocess.run(['gcc','-O3','-shared','-fPIC','-mavx2','-mfma','-fopenmp',
                        str(HERE/'role_dot.c'),'-o',str(lib)],check=True)
        kernel=ctypes.CDLL(str(lib)).dot6x8
        mat=np.ctypeslib.ndpointer(np.float64,ndim=2,flags='C_CONTIGUOUS')
        panel=np.ctypeslib.ndpointer(np.float64,ndim=3,shape=(128,1024,8),flags='C_CONTIGUOUS')
        kernel.argtypes=[mat,panel,mat,ctypes.c_int,ctypes.c_int]
        kernel.restype=ctypes.c_int
        yield kernel


def pack(w):
    return np.ascontiguousarray(w.reshape(128,8,1024).transpose(0,2,1),dtype=np.float64)


def multiply(kernel,a,panel,nthreads):
    check(a.ndim==2 and a.shape[1]==1024 and 0<len(a)<=6144,"input shape")
    n=(len(a)+5)//6*6
    x=np.zeros((n,1024),np.float64)
    x[:len(a)]=a
    y=np.empty_like(x)
    check(kernel(x,panel,y,n,nthreads)==0,"kernel")
    check(np.isfinite(y).all(),"nonfinite")
    return y[:len(a)]


def trial(kernel,nthreads):
    rng=np.random.default_rng(784)
    w=rng.integers(-(1<<20),1<<20,(1024,1024),dtype=np.int64)
    p=pack(w)
    for n in (1,6,7,37):
        a=rng.integers(-(1<<22),1<<22,(n,1024),dtype=np.int64)
        expected=np.einsum("ik,jk->ij",a,w,optimize=False)
        check(np.array_equal(expected,multiply(kernel,a,p,nthreads)),"integer control")
    return dict(scalar_checks=51*1024,threads=nthreads)


def optimized(kernel,nthreads,limit):
    rows={}
    root_seen=None
    @contextmanager
    def use(ep,audit):
        nonlocal root_seen
        original=ep.contract
        body=ep.body
        cache={}
        for k in ("reused","computed","evictions"):
            audit.setdefault(k,0)
        def norm2(z,m):
            if m*1024>=1<<63 or int(np.abs(z).sum(axis=1).max())*m>=1<<63:
                return 1<<106
            return int(np.einsum("ik,ik->i",z,z,optimize=False).max())
        def dot(a,w,shift):
            if w.shape!=(1024,1024) or len(a)>6144:
                return original(a,w,shift)
            check(a.dtype==w.dtype==np.int64 and a.ndim==2 and a.shape[1]==1024,"integer matrices")
            if id(w) not in cache:
                m=ep.maxabs(w)
                cache[id(w)]=(w,pack(w),norm2(w,m),m)
            _,p,bound,m=cache[id(w)]
            ma=ep.maxabs(a)
            check(m*ma*1024<1<<62,"original bound")
            if ma>=1<<53 or m>=1<<53 or bound*norm2(a,ma)>=1<<106:
                audit["integer_fallbacks"]+=1
                return original(a,w,shift)
            audit["exact_gemm_calls"]+=1
            return multiply(kernel,a,p,nthreads)/(1<<shift)
        def memo(events,root):
            nonlocal root_seen
            if root_seen is None:
                root_seen=root.resolve()
            check(root.resolve()==root_seen and events.ndim==3 and events.shape[1:]==(4,32),"body")
            unique,inv=np.unique(events.reshape(-1,32),axis=0,return_inverse=True)
            keys=[(x.dtype.str,x.tobytes()) for x in unique]
            missing=[i for i,k in enumerate(keys) if k not in rows]
            audit["reused"]+=len(keys)-len(missing)
            audit["computed"]+=len(missing)
            if missing:
                selection=missing+[missing[-1]]*((-len(missing))%4)
                fresh=body(unique[selection].reshape(-1,4,32),root).reshape(-1,1024)
                for i,v in zip(missing,fresh):
                    rows[keys[i]]=v.copy()
            result=np.stack([rows[k] for k in keys])[inv.reshape(-1)]
            if len(rows)>limit:
                for k in list(rows)[:len(rows)-limit]:
                    del rows[k]
                    audit["evictions"]+=1
            return result.reshape(len(events),4,1024)
        try:
            ep.contract=dot
            ep.body=memo
            yield
        finally:
            ep.contract=original
            ep.body=body
    return use


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("kit",type=Path)
    p.add_argument("corpus",type=Path)
    p.add_argument("--mode",choices=("first","later"),default="first")
    p.add_argument("--start",type=int,default=1)
    p.add_argument("--stop",type=int,default=34)
    p.add_argument("--threads",type=int,choices=range(1,5),default=2)
    p.add_argument("--rows",type=int,default=16384)
    a=p.parse_args()
    check(0<=a.rows<=65536 and 1<=a.start<=a.stop<=34,"arguments")
    with build() as kernel:
        controls=trial(kernel,a.threads)
        rr.proof.exact_large_dots=optimized(kernel,a.threads,a.rows)
        receipt=rr.run(a.kit,a.corpus,a.mode,a.start,a.stop)
        receipt["controls"]=controls
        print(json.dumps(receipt,sort_keys=True,indent=2))
