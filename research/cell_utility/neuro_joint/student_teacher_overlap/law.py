"""Two refinements of the published hardest witness. Exact rational enclosures."""
from collections import defaultdict
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as Q
from hashlib import sha256
from math import floor,log,log1p
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_ratio import fit as f
from ..student_teacher_ratio import power as p

HERE=Path(__file__).parent
E,t,check=p.E,f.t,f.check
S=1<<62
ALPHA=Q(1,1024)
BETA=Q(1,20)
BASES=(64,128,256)
CAP=1649
R=10**15


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    args=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        binary=Path(tmp)/"step.so"
        subprocess.run([compiler,*args,"step.cc","-o",binary],cwd=HERE,check=True)
        lib=ct.CDLL(str(binary))
        fn=lib.increment
        ix=np.ctypeslib.ndpointer(np.int32,ndim=1,flags="C_CONTIGUOUS")
        mass=np.ctypeslib.ndpointer(np.uint64,ndim=1,flags="C_CONTIGUOUS")
        target=np.ctypeslib.ndpointer(np.uint64,ndim=1,flags="C_CONTIGUOUS,WRITEABLE")
        fn.argtypes=[ct.c_int,ct.c_int,ix,mass,target]
        fn.restype=ct.c_int
        meta=t.metadata(binary.read_bytes())
        meta.update(flags=args,compiler=sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        def apply(law,state):
            shifts,masses=law
            check(len(shifts)==len(masses))
            check(fn(len(state),len(shifts),shifts,masses,state)==1)
        yield apply,meta


def source(raw,packet):
    basis,_=f.projection(raw,packet)
    record=p.a.read("../student_teacher_ratio/fit")
    _,rho=p.rebuild(basis,record)
    counts=[f.mixture(basis,x,w) for x,w in zip((75,95),record["choices"],strict=True)]
    check(min(map(min,counts))>0 and p.a.affinity(*counts)==rho)
    return counts,rho


def refinement(x,y,step):
    check(x>0 and y>0)
    base=Q(step+1,step)
    # A float proposes j. Exact comparisons determine the true interval.
    k=floor(log(y/x)/log1p(1/step))
    z=base**k
    while x*z>y:
        k-=1
        z/=base
    while x*z*base<=y:
        k+=1
        z*=base
    check(x*z<=y<x*z*base)
    upper=(y-x*z)/(z*base-z)
    lower=x-upper
    check(upper>=0 and lower>0 and lower*z+upper*z*base==y)
    nearest=k+int(y*y>x*x*z*z*base)
    return k,lower,upper,z,nearest


def kernels(counts,step,split):
    total=sum(counts[0])
    check(total==sum(counts[1]))
    p0,p1=defaultdict(Q),defaultdict(Q)
    choices=[]
    for x,y in zip(*counts,strict=True):
        k,lower,upper,z,nearest=refinement(x,y,step)
        if split:
            p0[k]+=lower
            p0[k+1]+=upper
            p1[k]+=lower*z
            p1[k+1]+=y-lower*z
        else:
            p0[nearest]+=x
            p1[nearest]+=y
        choices.append(k if split else nearest)
    check(sum(p0.values())==sum(p1.values())==total)
    result=[]
    for dist in (p0,p1):
        pairs=[(k,S*v//total) for k,v in sorted(dist.items()) if S*v>=total]
        check(S-128<sum(v for _,v in pairs)<=S)
        result.append((np.asarray([k for k,_ in pairs],dtype=np.int32),
                       np.asarray([v for _,v in pairs],dtype=np.uint64)))
    return result,choices


def crossing(row,target):
    check(0<=target<S)
    cumulative=np.cumsum(row[::-1],dtype=np.uint64)
    index=len(row)-1-int(np.searchsorted(cumulative,np.uint64(target),side="right"))
    check(0<=index<len(row))
    return index


def evidence(states,step,n,split):
    x,y=states
    check(x.shape==y.shape and len(x)%2==1)
    lost_p=S-int(x.sum())
    lost_q=S-int(y.sum())
    error=2*n*E
    check(min(lost_p,lost_q)>=0)
    target=S//1024 if split else (S*(ALPHA-error))//1-lost_p
    i=crossing(x,target)
    u=i-len(x)//2
    pgt,qlt=int(x[i+1:].sum()),int(y[:i].sum())
    pe,qe=int(x[i]),int(y[i])
    check(pgt<=target<pgt+pe)
    out=dict(n=n,index=u,missing=[lost_p,lost_q],strict=[pgt,qlt],tie=[pe,qe])
    if split:
        # For a = r^u, the minimum uses Q up to u and weighted P thereafter.
        weight=Q(step+1,step)**u
        overlap=Q(qlt+qe,S)+weight*Q(pgt,S)
        budget=weight*ALPHA+BETA+(1+weight)*error
        out.update(success=overlap>budget,weight_floor=weight*R//1,overlap_floor=overlap*R//1,
                   required_ceiling=-((-R*budget)//1),gap_floor=(overlap-budget)*R//1)
    else:
        # Accept on scores >u, randomize at u. Charge every dropped mass as an error.
        tie=Q(target-pgt,pe)
        false=(pgt+tie*pe+lost_p)/S+error
        miss=(qlt+(1-tie)*qe+lost_q)/S+error
        check(0<=tie<1 and false<=ALPHA)
        out.update(success=miss<=BETA,probability=str(tie),
                   false_ceiling=-((-R*false)//1),miss_ceiling=-((-R*miss)//1))
    return out
