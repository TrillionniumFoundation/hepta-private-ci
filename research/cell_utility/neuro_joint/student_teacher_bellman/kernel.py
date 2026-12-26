"""Assemble directed finite-state lower recursions from the original 12 public laws."""
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_overlap import verify as old
from ..student_teacher_ratio import fit as f

HERE=Path(__file__).parent
check,t,E=f.check,f.t,f.E
S=1<<42
R=10**15
SIZES=(64,128,256)
SIDES=(75,95)
GOAL={75:Q(1,1024),95:Q(1,20)}


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"tail.so"
        subprocess.run([compiler,*flags,"tail.cc","-o",target],cwd=HERE,check=True)
        dll=ct.CDLL(str(target))
        fn=dll.bellman
        index=np.ctypeslib.ndpointer(np.int32,ndim=1,flags="C_CONTIGUOUS")
        values=np.ctypeslib.ndpointer(np.uint64,ndim=2,flags="C_CONTIGUOUS")
        output=np.ctypeslib.ndpointer(np.uint64,ndim=1,flags="C_CONTIGUOUS,WRITEABLE")
        fn.argtypes=[ct.c_int]*3+[index,values,output]
        fn.restype=ct.c_int
        meta=t.metadata(target.read_bytes())
        meta.update(flags=flags,compiler=sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        def apply(share,shifts,weights,state):
            check(weights.shape==(len(shifts),12) and share in SIDES)
            check(fn(share,len(state),len(shifts),shifts,weights,state)==1)
        yield apply,meta


def original(raw,packet):
    states,_=f.projection(raw,packet)
    rows=[row for z in (False,True) for hit,row in states.values() if hit==z]
    check(len(rows)==12 and all(sum(row)==f.T*f.T for row in rows))
    check(sum(hit for hit,_ in states.values())==4)
    return rows


def source(grid):
    scan=old.load("scan")
    strong=old.load("verified")
    check(sha256((old.HERE/"scan.json").read_bytes()).hexdigest()==strong["source"])
    check(strong["necessary"]==strong["single_pair"]==944)
    test=scan["grids"][str(grid)]["single_pair"]
    return test["score"],test["rows"]["944"]["index"]+1


def group(rows,labels):
    shifts=sorted(set(labels))
    grouped=[]
    for row in rows:
        check(len(labels)==len(row)==64 and min(row)>=0)
        grouped.append([sum(x for i,x in zip(labels,row,strict=True) if i==j) for j in shifts])
        check(sum(grouped[-1])==sum(row))
    return shifts,grouped


def kernel(shifts,grouped):
    weights=[[x*S//sum(row) for x in row] for row in grouped]
    check(all(S-len(shifts)<sum(w)<=S for w in weights))
    return np.asarray(shifts,dtype=np.int32),np.ascontiguousarray(np.array(weights,dtype=np.uint64).T)


def top(no,yes,share):
    if share==75:
        return max(no,(no+3*yes)/4)
    check(share==95)
    return max(yes,(no+19*yes)/20)


def moment(shifts,grouped,base,share):
    low=min(shifts)
    high=max(shifts)
    check(low<0<high)
    a,b=base.numerator,base.denominator
    den=a**(-low)*b**high
    coeff=[a**(j-low)*b**(high-j) for j in shifts]
    values=[Q(sum(x*c for x,c in zip(row,coeff,strict=True)),sum(row)*den) for row in grouped]
    u,v=max(values[:8]),max(values[8:])
    cap=top(u,v,share)
    check(cap>0 and cap<=1)
    return u,v,cap


def start(radius):
    x=np.zeros(2*radius+1,dtype=np.uint64)
    x[radius:]=S
    return x


def guard(grid,side,labels,rows):
    step=labels if side==75 else [-x for x in labels]
    shifts,grouped=group(rows,step)
    base=Q(2*grid+2,2*grid+1)
    u,v,m=moment(shifts,grouped,base,side)
    # Uniform truncation cost for starts in [-16d,16d].
    radius=72*grid
    center=16*grid
    edge=base**(-radius)+base**(center-radius)
    outer=-((-edge*R)//1)
    coeff=[-((-x*R)//1) for x in (u,v,m)]
    check(coeff[-1]<=R and outer<R//10**8)
    return dict(kernel=kernel(shifts,grouped),state=start(radius),
                info=dict(side=side,moments=coeff,edge=outer,base=str(base),terms=len(shifts),
                          radius=radius,center=center))


def limits(state,info,n):
    radius=info["radius"]
    center=info["center"]
    side=info["side"]
    check(len(state)==2*radius+1 and (state[1:]>=state[:-1]).all())
    lo=GOAL[side]+2*n*E
    hi=GOAL[side]-2*n*E-Q(n*(info["terms"]+1),S)-Q(info["edge"],R)
    check(0<hi<=lo<1)
    must=int(np.searchsorted(state,np.uint64((lo*S)//1),side="right"))-1-radius
    allowed=int(np.searchsorted(state,np.uint64((hi*S)//1),side="right"))-1-radius
    check(-radius<=must<radius and -center<=allowed<=must)
    return must,min(center,allowed)


def interval(value,info,n):
    error=2*n*E
    low=Q(value,S)-error
    high=Q(value+n*(info["terms"]+1),S)+error+Q(info["edge"],R)
    return [max(0,(low*R)//1),min(R,-((-high*R)//1))]
