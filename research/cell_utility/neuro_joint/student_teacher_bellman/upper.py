"""A second Bellman computation with upward rounding and different clipping rules."""
from contextlib import contextmanager
import ctypes
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_separate import audit as a

HERE=Path(__file__).parent
U=1<<46
R=10**15
check=a.check


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    args=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"upper.so"
        subprocess.run([compiler,*args,"upper.cc","-o",path],cwd=HERE,check=True)
        lib=ctypes.CDLL(str(path))
        fn=lib.raise_tail
        pointer=lambda dtype,rank:np.ctypeslib.ndpointer(dtype,ndim=rank,flags="C_CONTIGUOUS")
        fn.argtypes=[ctypes.c_int]*3+[pointer(np.int32,1),pointer(np.uint64,2),ctypes.c_uint64,pointer(np.uint64,1)]
        fn.restype=ctypes.c_int
        info=dict(flags=args,binary=sha256(path.read_bytes()).hexdigest(),
                  compiler=sha256(compiler.read_bytes()).hexdigest(),
                  version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        def step(side,shifts,mass,base,buf):
            check(mass.shape==(12,len(shifts)) and buf.flags.writeable)
            check(fn(side,len(buf),len(shifts),shifts,mass,base,buf)==1)
        yield step,info


def source(raw,packet):
    _,masses,_,_=a.old.read(raw,packet)
    _,bins=a.project(a.read("fit"),masses)
    return a.populations(bins)


def build(laws,score,side,grid):
    labels=score if side==75 else [-v for v in score]
    moves=sorted(set(labels),reverse=True)
    reverse={key:i for i,key in enumerate(moves)}
    factor=Q(2*grid+2,2*grid+1)
    powers=[factor**j for j in labels]
    rows=[]
    moments={False:[],True:[]}
    for event,hist in sorted(laws.values(),key=lambda row:row[0]):
        row=[0]*len(moves)
        for j,d in zip(labels,hist,strict=True):
            row[reverse[j]]+=d
        den=sum(hist)
        check(den==a.T**2)
        moments[event].append(sum(x*y for x,y in zip(hist,powers,strict=True))/den)
        rows.append([-((-U*x)//den) for x in row])
    check(len(moments[False])==8 and len(moments[True])==4)
    h=max(moments[side==95])
    dual=max((side*y+(100-side)*x)/100 for x in moments[False] for y in moments[True])
    check(max(h,dual)<1)
    radius=68*grid
    central=16*grid
    guard=-((-U*factor**(-radius))//1)
    edge=-((-R*factor**(central-radius))//1)
    state=np.array([guard]*radius+[U]*(radius+1),dtype=np.uint64)
    data=side,np.array(moves,dtype=np.int32),np.array(rows,dtype=np.uint64),guard,state
    summary=dict(step=side,cut=radius,center=central,floor=guard,edge=edge,terms=len(moves),
                 maximum=-((-R*max(h,dual))//1))
    return data,summary


def window(n,state,info):
    check((state[1:]>=state[:-1]).all())
    goal=Q(1,1024) if info["step"]==75 else Q(1,20)
    shift=(goal-2*n*a.E)*U
    valid=int(np.searchsorted(state,np.uint64(shift//1),side="right"))-1-info["cut"]
    error=2*n*a.E+Q(info["edge"],R)+Q(info["floor"]+n*(1+info["terms"]),U)
    ceiling=(goal+error)*U
    bound=int(np.searchsorted(state,np.uint64(ceiling//1),side="right"))-1-info["cut"]
    check(-info["center"]<=valid<=bound<=info["center"])
    return valid,bound,error


def risk(n,record,x):
    data,info=record
    check(abs(x)<=info["center"])
    y=Q(int(data[-1][info["cut"]+x]),U)
    _,_,error=window(n,data[-1],info)
    return [max(0,((y-error)*R)//1),min(R,-((-(y+2*n*a.E)*R)//1))]
